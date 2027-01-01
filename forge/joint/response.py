"""Additional response hypotheses and a bounded outer position loop.

These are planner models. Their disturbances are approximations. Evaluation
uses separate dynamics, controllers, integrators and unseen parameters.
"""

from __future__ import annotations

import ctypes
import os
import platform
import subprocess
import sys
from functools import lru_cache

import numpy as np

from forge.io import ROOT, require, sha

from .dynamics import PARAMETERS
from .task import RAD, STEP

NAMES = PARAMETERS + (
    "offset_Nm",
    "onset_rad",
    "resistance_Nm_rad",
    "resistance_Nms_rad",
    "fade",
    "rise_s",
    "load_delta",
)
SIZE = len(NAMES)


@lru_cache(maxsize=1)
def kernel():
    source = ROOT / "native/feedback.cpp"
    code = sha(source)[:15] + sha(source.with_name("joint.cpp"))[:15]
    folder = ROOT / "out/bin"
    folder.mkdir(exist_ok=True, parents=True)
    lib = folder / f"drive-{code}-{sys.platform}-{platform.machine()}.so"
    if not lib.exists():
        dst = lib.with_suffix(f".{os.getpid()}.tmp")
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-O3",
                "-fno-fast-math",
                "-ffp-contract=off",
                "-fPIC",
                "-shared",
                "-pthread",
                "-Wall",
                "-Wextra",
                "-Werror",
                str(source),
                "-o",
                str(dst),
            ],
            check=True,
        )
        dst.replace(lib)
    run = ctypes.CDLL(str(lib)).rb_response
    run.restype = ctypes.c_int
    run.argtypes = [ctypes.c_int] * 2 + [ctypes.c_double] + [ctypes.c_void_p] * 9 + [ctypes.c_int] * 2
    return run


def extend(models):
    a = np.atleast_2d(np.asarray(models, float))
    require(a.ndim == 2 and a.shape[1] in (13, SIZE), "unexpected response law")
    return a if a.shape[1] == SIZE else np.pad(a, ((0, 0), (0, SIZE - 13)))


def response(engine, rig, models, bodies, commands, springs, rates, *, details=False, refine=1):
    """Simulate one common 100 Hz target with independent programs. Count every forward prediction."""
    rows = [
        extend(models),
        *(np.atleast_2d(np.asarray(x, float)) for x in (bodies, commands, springs)),
        np.asarray(rates, float).reshape(-1, 1),
    ]
    n = max(map(len, rows))
    m = len(rig.time)
    require(
        all(
            a.ndim == 2
            and a.shape[1] == k
            and len(a) in (1, n)
            and np.isfinite(a).all()
            and np.max(abs(a)) <= 1e6
            for a, k in zip(rows, (SIZE, 6, m, 12, 1), strict=True)
        ),
        "invalid response batch",
    )
    require(
        1 <= n <= 100000
        and 2 <= m <= 801
        and n * m <= 4_000_000
        and type(refine) is int
        and 1 <= refine <= 8,
        "request too large",
    )
    p, a, u, s, r = [np.ascontiguousarray(np.broadcast_to(x, (n, x.shape[1]))) for x in rows]
    require(
        np.all(p[:, [0, 3]] > 0)
        and np.all(p[:, :10] >= 0)
        and np.all(p[:, 12] >= 0)
        and np.all(p[:, 15:19] >= 0)
        and np.all(p[:, 17] < 0.85)
        and np.all(abs(p[:, 19]) < 0.6)
        and np.all(a[:, :4] >= 0)
        and np.all(s[:, [4, 5, 10, 11]] >= 0)
        and np.all((r >= 0) & (r <= 16)),
        "unphysical response parameter",
    )
    goal = rig.profile()[0]
    limits = np.array([*rig.stroke, rig.slew * RAD])
    y = np.empty((n, m))
    extra = np.empty((n, m, 6)) if details else None
    args = [x.ctypes.data if x is not None else None for x in (p, a, u, s, y, extra, goal, limits, r)]
    require(kernel()(n, m, STEP, *args, engine.workers, refine) == 0, "feedback integration failed")
    engine.calls += 1
    engine.runs += n
    engine.samples += n * m
    return (y, extra) if details else y


def control(rig, program, measured):
    """Dry replay of a motor-side position stream. Each target is ready one tick before use."""
    base = program.command
    y = np.asarray(measured)
    require(y.shape == base.shape and np.isfinite(y).all(), "incomplete joint readings")
    if not program.integral:
        return base.copy()
    delta = STEP * rig.slew * RAD
    goal = rig.profile()[0]
    out = base.copy()
    trim = 0.0
    for j in range(len(y) - 1):
        proposed = trim * (1.0 - STEP * 0.32) + STEP * program.integral * (goal[j] - y[j])
        raw = base[j + 1] + max(-15 * RAD, min(15 * RAD, proposed))
        out[j + 1] = max(rig.stroke[0], out[j] - delta, min(raw, rig.stroke[1], out[j] + delta))
        trim = out[j + 1] - base[j + 1]
    return out


def disturbance(p, q, v):
    """Extra resisting torque at the specified angle and speed, broadcastable in time."""
    if len(p) < SIZE:
        return 0.0
    side = 1 if p[14] >= 0 else -1
    depth = side * (q - p[14])
    return p[13] * np.cos(q) + np.where(
        depth > 0, side * np.maximum(0.0, p[15] * depth + p[16] * side * v), 0.0
    )


def demand(p, inertia, gravity, q, v, acc):
    """Inverse effort including the inferred extra load, before dry and load-dependent friction."""
    mass = 1.0 + p[19] if len(p) >= SIZE else 1.0
    return (
        (inertia * mass + p[0]) * acc
        + gravity * mass * np.sin(q)
        + (p[4] + p[12]) * v
        - p[10]
        + disturbance(p, q, v)
    )
