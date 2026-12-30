"""Measurement harness for a latch that cannot inspect future samples or outcomes."""

from __future__ import annotations

import argparse
import copy
import math
import subprocess
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random

import numpy as np

from checks.containment import STEPS, WHEELS, accepted, measure, rig
from checks.motion.full_hold import BASE, CONDITIONS
from checks.motion.records import emit
from checks.motion.rig import run
from checks.short_deck import cells
from forge.io import ROOT, digest, read, require, save, sha
from forge.judge import check_binding, official
from forge.physics import Conditions
from forge.repair.chassis import HERE
from forge.repair.kit import construct, lookup
from forge.repair.latch import observe
from forge.repair.menu import catalogue
from forge.repair.surfaces import Drawing
from forge.tracker import centroids

FIXED = (3050, 3350, 3500, 3850)
SENSOR = ROOT / "forge/repair/latch.py"
NAMED = ("deck02/283", "deck07/283")


def tagged(t):
    return BASE if t == 3050 else BASE + "@" + str(t)


def shuffled(n, token, limits):
    rng = Random(token)
    cols = []
    for lo, hi in limits:
        c = [lo + (i + rng.random()) * (hi - lo) / n for i in range(n)]
        rng.shuffle(c)
        cols.append(c)
    return list(zip(*cols, strict=True))


def full_cases():
    old = {n: STEPS[n] for n in CONDITIONS}
    fresh = shuffled(12, "brake-full/1", [(0.94, 1.12), (0, 0.11), (-0.0015, 0.0015)])
    return {**old, **{f"test{i:02d}": t for i, t in enumerate(fresh)}}


def reduced_cases():
    previous = cells()[0]
    cases = {n: previous[n] for n in NAMED}
    for i, (grip, power, delay, lip, short, drag, shift) in enumerate(
        shuffled(
            48,
            "brake-spatial/1",
            [
                (0.60, 1.04),
                (0.76, 1.14),
                (0, 0.12),
                (-0.001, 0.004),
                (0.05, 0.085),
                (0.018, 0.061),
                (-0.005, 0.005),
            ],
        )
    ):
        cases[f"holdout{i:02d}/283"] = (
            Conditions(grip=grip, power=power, delay=delay, drag=drag, shift=shift),
            lip,
            -short,
        )
    return cases


def project_reduced(poses, robot):
    # Rotate the axle midpoint offset from the CoM into camera coordinates.
    dx = (0.5 - robot["front_weight"]) * robot["base"]
    dz = robot["radius"] - robot["height"]
    for x, z, theta, _ in poses:
        a = theta / 1000
        yield (
            x + 200 * (dx * math.cos(a) - dz * math.sin(a)),
            z + 200 * (dx * math.sin(a) + dz * math.cos(a)),
        )


def project_full(records):
    # At 100 Hz, use the most recent sample on the GO clock (within one 10 ms step).
    times = np.array([r["t"] for r in records])
    for i in range(32):
        j = int(np.searchsorted(times, i / 8 + 0.0006, side="right")) - 1
        if j < 0 or abs(times[j] - i / 8) >= 0.011:
            # The solver can terminate after leaving the finite board. A missing
            # decision sample must abort the request, never extrapolate a pose.
            return
        xyz = np.mean([records[j]["parts"][w][0] for w in WHEELS], axis=0)
        yield xyz[0] * 200, xyz[2] * 200


def read_frames(source):
    # Independent intra frames. The decoder consumes one RGB image per request.
    y, x = np.mgrid[:180, :320]
    for u, v in source:
        image = np.full((180, 320, 3), [223, 228, 222], np.uint8)
        image[:, 60::40] = [158, 181, 181]
        image[(x - 60 - u) ** 2 + (y - 140 + v) ** 2 <= 25] = [249, 20, 16]
        data = zlib.compress(image.tobytes(), 1)
        restored = np.frombuffer(zlib.decompress(data), dtype=np.uint8).reshape(image.shape)
        dot = centroids([restored])[0]
        yield None if dot is None else round(dot[0] - 60)


def branch(source):
    prefix = []

    def stream():
        for v in read_frames(source):
            prefix.append(v)
            yield v

    action = observe(stream())
    return {"prefix": prefix, "sha256": digest(prefix), **action}


def program(item, ms):
    r = copy.deepcopy(item)
    r["program"][-1]["t"] = ms / 1000
    return r


def test_reduced(first, name, world, ms):
    item = program(first, ms)
    draw = Drawing("ramp", 352 + 1000 * world[2])
    score, poses = run(item, draw, world[0], 0.0005, legacy=(name, world))
    return score, project_reduced(poses, item["model"])


def multibody(args):
    name, scenario, path, fingerprint, limit = args
    sim = rig(path, fingerprint, scenario)
    result = sim.run(t_max=limit, stop_on_result=False, fps=100)
    decision = branch(project_full(sim.record))
    incomplete = bool(result["diverged"] or result["t_end"] < limit - 0.001)
    if limit < 10:
        # A discarded continuation past a latched prefix is never used to
        # score a candidate. The actual branch has to reproduce its prefix.
        print(
            "PREFIX",
            name,
            result["t_end"],
            bool(result["diverged"]),
            len(decision["prefix"]),
            decision["reason"],
            flush=True,
        )
        return name, decision
    if incomplete:
        return (
            name,
            decision,
            {
                "held": False,
                "crossed": bool(result.get("crossed") or result.get("passed")),
                "window": None,
                "incomplete": True,
                "diverged": bool(result["diverged"]),
                "t_end": result["t_end"],
            },
        )
    positions = np.array([[r["parts"][w][0] for w in WHEELS] for r in sim.record])
    times = np.array([r["t"] for r in sim.record])
    brakes = {
        e.split(":")[0]: float(t) for t, e in result["events"] if e in ("motor_f: brake", "motor_r: brake")
    }
    window = measure(
        positions,
        times,
        result.get("reached_goal_s"),
        sim.ob.params["plateau_x_m"],
        sim.ob.params["rise_m"],
        brakes,
    )
    row = {
        "brake": brakes,
        "window": window,
        "crossed": bool(result.get("crossed") or result.get("passed")),
        "goal_s": result.get("reached_goal_s"),
    }
    return name, decision, {"held": accepted(row), **row}


def gate(times, folder):
    res = {}
    for ms in sorted(times):
        token = tagged(ms)
        _, path = construct(token, folder / token)
        r = lookup(token, path) if ms in FIXED else official(path, "ramp", 1)
        check_binding(r, path, "ramp", 1)
        require(
            len(r["nudges"]) == 2 and not any(v.get("error") for v in [r["plain"], *r["nudges"]]),
            "incomplete qualification",
        )
        res[str(ms)] = r
        print("MEASURE", ms, r["passed"], flush=True)
    return res


def acquire(folder):
    _, path = construct(tagged(4050), folder / "prefix")
    requests = [(name, scene, path, sha(path), 4.10) for name, scene in full_cases().items()]
    with ProcessPoolExecutor(max_workers=2) as pool:
        full = dict(pool.map(multibody, requests))
    first = catalogue("ridge")[BASE]
    shorter = {}
    for n, c in reduced_cases().items():
        _, stream = test_reduced(first, n, c, 4050)
        shorter[n] = branch(stream)
    times = {q["brake_ms"] for q in (*full.values(), *shorter.values()) if q["brake_ms"] is not None}
    proofs = gate(times | set(FIXED), folder / "schedule")
    return {
        "source": sha(SENSOR),
        "initial": first["sha256"],
        "full": full,
        "reduced": shorter,
        "qualifications": proofs,
    }


def locked(folder):
    file = HERE / "brake-picks.json"
    require(
        file.read_bytes()
        == subprocess.check_output(["git", "show", "HEAD:study/motion/brake-picks.json"], cwd=ROOT),
        "uncommitted choices",
    )
    r = read(file)
    require(
        r["source"] == sha(SENSOR)
        and r["full"].keys() == full_cases().keys()
        and r["reduced"].keys() == reduced_cases().keys(),
        "controller drift",
    )
    for pop in ("full", "reduced"):
        for v in r[pop].values():
            require(
                digest(v["prefix"]) == v["sha256"]
                and observe(iter(v["prefix"])) == {k: v[k] for k in ("reason", "frame", "brake_ms")},
                "prefix drift",
            )
    programs = {}
    for text, v in r["qualifications"].items():
        token = tagged(int(text))
        _, path = construct(token, folder / token)
        check_binding(v, path, "ramp", 1)
        if v["passed"]:
            programs[int(text)] = (path, sha(path))
    require(set(FIXED) <= programs.keys(), "missing fixed control")
    return r, programs


def score(picks, programs, mode):
    results = {"choices": digest(picks), "rows": {}}
    if mode == "full":
        tasks = []
        for name, s in full_cases().items():
            chosen = picks["full"][name]["brake_ms"]
            candidates = {chosen} | (set(FIXED) if name not in CONDITIONS else set())
            for ms in sorted(k for k in candidates if k in programs):
                p, h = programs[ms]
                tasks.append(((name, ms), s, p, h, 10.0))
        for name in CONDITIONS:
            results["rows"][name] = {str(ms): read(HERE / "full-hold.json")[tagged(ms)][name] for ms in FIXED}
        with ProcessPoolExecutor(max_workers=2) as pool:
            for (name, ms), obs, v in pool.map(multibody, tasks):
                record = results["rows"].setdefault(name, {})
                if ms == picks["full"][name]["brake_ms"]:
                    v["prefix_match"] = obs == picks["full"][name]
                record[str(ms)] = v
                print("REPLAYED", name, ms, v["held"], v.get("prefix_match"), flush=True)
    else:
        from checks.spatial import trial

        first = catalogue("ridge")[BASE]
        for name, world in reduced_cases().items():
            chosen = picks["reduced"][name]["brake_ms"]
            table = results["rows"].setdefault(name, {})
            for ms in sorted(({chosen} | set(FIXED)) & programs.keys()):
                value, stream = test_reduced(first, name, world, ms)
                v = {"held": value["reason"] == "pass", **value}
                if name in NAMED or int(name[7:9]) < 12:
                    v["fine"] = trial(program(first, ms), name, world, 0.00025)["reason"]
                if ms == chosen:
                    v["prefix_match"] = branch(stream) == picks["reduced"][name]
                table[str(ms)] = v
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("acquire", "full", "reduced"))
    parser.add_argument("--out", type=Path, default=ROOT / "out/brake")
    args = parser.parse_args()
    value = acquire(args.out) if args.stage == "acquire" else score(*locked(args.out), args.stage)
    save(args.out / (args.stage + ".json"), value)
    emit("brake-" + args.stage, value)
