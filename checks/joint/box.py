"""Compile Box2D only for independent evaluation. No external source is copied into a release."""

from __future__ import annotations

import ctypes
import functools
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from forge.io import ROOT, require, sha

REVISION = "9ebbbcd960ad424e03e5de6e66a40764c16f51bc"
CODE = ROOT / "checks/joint/box.cpp"


@functools.lru_cache(maxsize=1)
def compiled():
    src = Path(os.environ.get("BOX2D", ROOT / "out/box2d")).resolve()
    require((src / "include/box2d/box2d.h").is_file(), "point BOX2D to the v2.4.1 checkout")
    require(
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=src, text=True).strip() == REVISION
        and not subprocess.check_output(["git", "status", "--porcelain", "--", "include", "src"], cwd=src),
        "changed engine",
    )
    home = ROOT / "out/bin" / ("box-" + REVISION[:9])
    home.mkdir(parents=True, exist_ok=True)
    dest = home / ("evaluator-" + sha(CODE)[:16] + ".so")
    if not dest.exists():

        def compile_one(path):
            obj = home / (path.stem + "-" + sha(path)[:12] + ".o")
            if not obj.exists():
                tmp = obj.with_suffix(f".{os.getpid()}.tmp")
                subprocess.run(
                    [
                        "c++",
                        "-std=c++17",
                        "-O3",
                        "-DNDEBUG",
                        "-fPIC",
                        "-ffp-contract=off",
                        "-I" + str(src / "include"),
                        "-I" + str(src / "src"),
                        "-c",
                        str(path),
                        "-o",
                        str(tmp),
                    ],
                    check=True,
                )
                tmp.replace(obj)
            return str(obj)

        sources = sorted((src / "src").rglob("*.cpp")) + [CODE]
        require(len(sources) == 46, "incomplete solver")
        with ThreadPoolExecutor(4) as executor:
            paths = list(executor.map(compile_one, sources))
        temp = dest.with_suffix(f".{os.getpid()}.tmp")
        subprocess.run(["c++", "-shared", *paths, "-o", str(temp)], check=True)
        temp.replace(dest)
    run = ctypes.CDLL(str(dest)).check_box
    run.restype = ctypes.c_int
    run.argtypes = [ctypes.c_void_p] * 3 + [ctypes.c_int] * 2 + [ctypes.c_void_p] * 4
    return run


def simulate(geometry, parameters, rods, command, goal, law, steps=10):
    g, p, s, u, t, l = (
        np.ascontiguousarray(x, dtype=np.float64) for x in (geometry, parameters, rods, command, goal, law)
    )
    require(
        g.shape == (18,)
        and p.shape == (18,)
        and s.shape == (12,)
        and t.shape == u.shape
        and l.shape == (6,)
        and l[1] <= l[2]
        and l[3] >= 0
        and l[5] >= 0
        and u.ndim == 1
        and 2 <= len(u) <= 10001
        and type(steps) is int
        and 1 <= steps <= 50
        and all(np.isfinite(a).all() for a in (g, p, s, u, t, l)),
        "invalid trial",
    )
    out = np.zeros(((len(u) - 1) * steps + 1, 10))
    code = compiled()(
        g.ctypes.data,
        p.ctypes.data,
        s.ctypes.data,
        len(u),
        steps,
        u.ctypes.data,
        t.ctypes.data,
        l.ctypes.data,
        out.ctypes.data,
    )
    require(code == 0 and np.isfinite(out).all(), "Box2D trajectory failed")
    return out


if __name__ == "__main__":
    print("Independent evaluator", REVISION, bool(compiled()))
