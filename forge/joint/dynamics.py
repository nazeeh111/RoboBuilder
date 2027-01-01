"""Batch joint dynamics and interpretable alternatives. No dependency on evidence stores."""

from __future__ import annotations

import ctypes
import functools
import os
import platform
import subprocess
import sys
from dataclasses import dataclass

import numpy as np

from forge.io import ROOT, require, sha

PARAMETERS = (
    "rotor_kg_m2",
    "gain",
    "damping_gain",
    "drive_limit_Nm",
    "viscous",
    "breakaway_Nm",
    "delay_s",
    "velocity_filter_s",
    "deadband_rad",
    "load_drag",
    "bias_Nm",
    "zero_rad",
    "back_emf",
)
N = len(PARAMETERS)
ZERO = np.zeros(12)


@dataclass(frozen=True)
class Link:
    """Joint inertia and gravity coefficient from a uniform member and end load."""

    bar: float
    bar_mass: float
    reach: float
    mass: float
    inertia: float = 0.0

    def __post_init__(self):
        for x in (self.bar, self.bar_mass, self.reach, self.mass, self.inertia):
            require(
                type(x) in (int, float) and np.isfinite(x) and 0 <= x <= 100,
                "invalid length, mass or inertia",
            )

    @property
    def I(self):
        return self.bar_mass * self.bar**2 / 3 + self.mass * self.reach**2 + self.inertia

    @property
    def G(self):
        return 9.81 * (self.bar_mass * self.bar / 2 + self.mass * self.reach)

    def run(self, kp, kd=0.0, angle=0.0, speed=0.0):
        return np.array([self.I, self.G, kp, kd, angle, speed], float)


@functools.lru_cache(maxsize=1)
def kernel():
    source = ROOT / "native/joint.cpp"
    folder = ROOT / "out/bin"
    folder.mkdir(parents=True, exist_ok=True)
    lib = folder / f"joint-{sha(source)[:20]}-{sys.platform}-{platform.machine()}.so"
    if not lib.is_file():
        temp = lib.with_name(lib.name + f".{os.getpid()}")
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
                str(temp),
            ],
            check=True,
        )
        temp.replace(lib)
    fn = ctypes.CDLL(str(lib)).rb_step
    fn.argtypes = [ctypes.c_int] * 2 + [ctypes.c_double] + [ctypes.c_void_p] * 6 + [ctypes.c_int] * 3
    fn.restype = ctypes.c_int
    return fn


class Engine:
    """A batch call never mixes parameter sets. Count every simulated world."""

    def __init__(self, workers=None):
        self.workers = int(workers if workers is not None else os.environ.get("RB_JOBS", "1"))
        require(1 <= self.workers <= 16, "choose 1–16 threads")
        self.calls = self.runs = self.samples = 0

    def simulate(self, models, bodies, commands, step, assist=ZERO, *, details=False, refine=1):
        arr = [np.asarray(x, dtype=np.float64, order="C") for x in (models, bodies, commands, assist)]
        require(all(1 <= x.ndim <= 2 for x in arr), "expected vectors or matrices")
        p, a, u, s = [x.reshape(1, -1) if x.ndim == 1 else x for x in arr]
        n = max(len(p), len(a), len(u), len(s))
        m = u.shape[1]
        require(0 < n <= 250000 and 2 <= m <= 100000 and n * m <= 25_000_000, "batch size out of range")
        require(1e-5 <= step <= 0.125 and type(refine) is int and 1 <= refine <= 8, "bad timestep")
        require((p.shape[1], a.shape[1], s.shape[1]) == (N, 6, 12), "bad parameter count")
        require(
            all(len(x) in (1, n) and np.isfinite(x).all() for x in (p, a, u, s)),
            "nonfinite or unmatched inputs",
        )
        require(
            np.all(p[:, 0] > 1e-9)
            and np.all(p[:, 3] > 0)
            and np.all(p[:, :10] >= 0)
            and np.all(p[:, 12] >= 0)
            and np.all(a[:, :4] >= 0)
            and np.all(s[:, [4, 5, 10, 11]] >= 0)
            and all(np.abs(x).max() <= 1e6 for x in (p, a, u, s)),
            "unphysical input",
        )
        p, a, s = [np.ascontiguousarray(np.broadcast_to(x, (n, x.shape[1]))) for x in (p, a, s)]
        out = np.empty((n, m))
        ext = np.empty((n, m, 4)) if details else None
        error = kernel()(
            n,
            m,
            float(step),
            p.ctypes.data,
            a.ctypes.data,
            u.ctypes.data,
            s.ctypes.data,
            out.ctypes.data,
            ext.ctypes.data if details else None,
            int(len(u) == 1),
            self.workers,
            refine,
        )
        require(error == 0, "joint integration failed")
        self.calls += 1
        self.runs += n
        self.samples += n * m
        return (out, ext) if details else out


def moments(springs, angle):
    """Independent vector formula for torque, eye spacing and force."""
    x, y, r, t, k, free = np.moveaxis(np.asarray(springs, float), -1, 0)
    c, s = np.cos(angle), np.sin(angle)
    bx, by = r * c - t * s, r * s + t * c
    span = np.hypot(x - bx, y - by)
    force = k * np.maximum(0.0, span - free)
    return (bx * y - by * x) * force / np.maximum(1e-12, span), span, force
