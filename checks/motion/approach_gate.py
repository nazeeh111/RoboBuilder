"""Check immutable program files on stock Ramp 1 before any unfamiliar drawing is run."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from checks.containment import accepted
from checks.motion.beam_record import deposit
from checks.motion.passage_gate import test_run
from checks.motion.preload_gate import BASE, CHALLENGES, SLOTS, robot
from checks.motion.records import emit
from forge.assembly import sequence
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, encode, read, require, save, sha
from forge.judge import check_binding, official
from forge.physics import profile
from forge.repair.approach import EARLY
from forge.repair.chassis import HERE
from forge.repair.kit import task

FRAMES = {"V88": (32, -56), "V96": (40, -56)}
TIMES = (*EARLY, *SLOTS)
GATE = HERE / "approach-gate.json"


def machine(name, ms, home):
    require(name in FRAMES and type(ms) is int and ms in TIMES, "wrong drive or brake")
    _, path = robot("B88", BASE, home)
    d = read(path)
    f, r = FRAMES[name]
    for item in d["parts"]:
        loc = item["pos_mm"]
        loc[0] += f - 48 if loc[0] > 0 else r + 40 if loc[0] < 0 else 0
    d["name"] = name
    d["description"] = f"Two raised L drives at axle centres {f} and {r} mm. Simulation study only."
    d["motor_program"][-1]["t"] = ms / 1000
    return save(path, d)


def validate(name, ms, home):
    path = machine(name, ms, home)
    report = inspect(path, task())
    require(
        report["ok"] and not report["warnings"] and sum(report["bom"].values()) == 31,
        "failed assembly, inventory or motor checks",
    )
    if ms != BASE:
        return path
    f, r = FRAMES[name]
    require(round(1000 * profile(path)["base"], 4) == f - r, "wrong axle spacing")
    parts = {a["name"]: a["pos_mm"][0] for a in read(path)["parts"]}
    for suffix, sign, origin, base in (("f", 1, f, 0), ("r", -1, r, 4)):
        require((64 - abs(origin)) % 8 == 0 and 1 <= (64 - abs(origin)) // 8 <= 4, "outside beam")
        for tag in ("axle", "gear"):
            require(parts[tag + "_" + suffix] == origin, "misplaced axle")
        for tag in ("motor", "shaft", "pinion"):
            require(parts[tag + "_" + suffix] == origin - 16 * sign, "misplaced motor")
        pins = sorted(parts[f"pin{i}"] for i in range(base, base + 4))
        require(pins == sorted(origin - sign * k for k in (8, 8, 24, 24)), "misplaced pin")
    # Only part order comes from B88. Collision checks use this file's actual placement.
    _, template = robot("B88", BASE, home / "template")
    steps = sequence(read(template), "pair", report)
    require(len(screen(path, steps)["placements"]) == 31, "blocked insertion")
    return path


def passes(row):
    return row["judge"]["passed"] and all(v["held"] for v in row["stops"].values())


def menu(gate, name):
    return tuple(t for t in SLOTS if passes(gate[name][str(t)]))


def verify(gate, *, full=False):
    require(gate.keys() == FRAMES.keys(), "missing drive")
    ids = {}
    with tempfile.TemporaryDirectory() as tmp:
        for frame, group in gate.items():
            require(set(group) == set(map(str, TIMES)), "wrong brake grid")
            for key, row in group.items():
                p = (validate if full else machine)(frame, int(key), Path(tmp) / frame / key)
                j = row["judge"]
                check_binding(j, p, "ramp", 1)
                require(
                    j["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json")
                    and j["validate"]["ok"]
                    and not j["review_critical"]
                    and len(j["nudges"]) == 2
                    and all(not v.get("error") for v in [j["plain"], *j["nudges"]]),
                    "invalid stock check",
                )
                require(row["stops"].keys() == CHALLENGES.keys(), "missing stock condition")
                for v in row["stops"].values():
                    require(v["held"] == bool(v["complete"] and accepted(v)), "changed stock hold")
                    if v["window"]:
                        require(
                            v["window"]["samples"] == 501 and set(v["brakes"]) == {"motor_f", "motor_r"},
                            "missing wheel samples or motor receipts",
                        )
                ids[f"{frame}/{key}"] = sha(p)
            if full:
                print("STOCK", frame, menu(gate, frame), "early", [t for t in EARLY if passes(group[str(t)])])
    return ids


def acquire(frame):
    rows = {}
    for ms in TIMES:
        p = validate(frame, ms, ROOT / "out/approach-gate" / frame / str(ms))
        j = official(p, "ramp", 1)
        stops = {k: test_run(p, j["sha256"], "B88", setting) for k, setting in CHALLENGES.items()}
        rows[str(ms)] = {"judge": j, "stops": stops}
        print("SCREEN", frame, ms, j["passed"], [v["held"] for v in stops.values()], flush=True)
    emit("approach-gate", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    g = parser.add_mutually_exclusive_group()
    g.add_argument("--frame", choices=FRAMES)
    g.add_argument("--merge", type=Path)
    g.add_argument("--static", action="store_true")
    args = parser.parse_args()
    if args.frame:
        acquire(args.frame)
    elif args.static:
        with tempfile.TemporaryDirectory() as tmp:
            for f in FRAMES:
                print("STATIC", f, sha(validate(f, BASE, Path(tmp) / f)), flush=True)
    elif args.merge:
        gate = {k: read(args.merge / ("approach-gate-" + k.lower() + ".json")) for k in FRAMES}
        verify(gate, full=True)
        deposit(GATE, encode(gate) + b"\n")
    else:
        verify(read(GATE), full=True)
