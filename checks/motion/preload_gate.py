"""Two new staggered raised drives. Inspect the exact stock times before measuring a failed start."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from checks.containment import accepted
from checks.motion.beam_record import deposit
from checks.motion.passage_gate import test_run
from checks.motion.records import emit
from checks.motion.slope_gate import CHALLENGES
from forge.assembly import sequence
from forge.design import Build, inspect
from forge.insertion import screen
from forge.io import ROOT, encode, read, require, save, sha
from forge.judge import check_binding, official
from forge.physics import profile
from forge.repair.bare_frame import robot
from forge.repair.chassis import HERE
from forge.repair.kit import task

AXLES = {"P88": (40, -48), "P96": (56, -40)}
SLOTS = (2650, 2750, 2850, 2900, 3000, 3050)
BASE = 3050
GATE = HERE / "preload-gate.json"


def machine(frame, ms, place):
    require(frame in AXLES and type(ms) is int and ms in SLOTS, "unknown layout or slot")
    _, p = robot("B88", ms, place)
    d = read(p)
    f, r = AXLES[frame]
    for x in d["parts"]:
        a = x["pos_mm"]
        a[0] += f - 48 if a[0] > 0 else r + 40 if a[0] < 0 else 0
    d["name"] = frame
    d["description"] = f"Two L drives on 16-stud rails. Axles at X = {f} and {r} mm."
    return Build("pair", f - r, "8:24"), save(p, d)


def drawing(frame, p, info):
    # The P96 assembly uses asymmetric rail holes. Reuse only the common order,
    # explicitly deriving motor positions and holes from each drawing.
    d = read(p)
    f, r = AXLES[frame]
    with tempfile.TemporaryDirectory() as tmp:
        _, template = robot("B88", BASE, Path(tmp))
        steps = sequence(read(template), "pair", info)
    parts = {part["name"]: part for part in d["parts"]}
    require(sorted(parts) == sorted(k for s in steps for k in s["parts"]), "missing or duplicate part")
    holes = []
    for suffix, sign, centre, i in (("f", 1, f, 0), ("r", -1, r, 4)):
        h = (64 - abs(centre)) // 8
        holes.append(h)
        require(h in (1, 2, 3) and sign * (64 - h * 8) == centre, "axle off pitch")
        for tag in ("axle", "gear"):
            require(parts[tag + "_" + suffix]["pos_mm"][0] == centre, "inconsistent axle")
        for tag in ("motor", "shaft", "pinion"):
            require(parts[tag + "_" + suffix]["pos_mm"][0] == centre - 16 * sign, "inconsistent drive")
        require(
            sorted(parts[f"pin{j}"]["pos_mm"][0] for j in range(i, i + 4))
            == sorted([centre - sign * t for t in [8, 8, 24, 24]]),
            "pin mismatch",
        )
    a, b = holes
    steps[0]["action"] = (
        f"Disconnect the battery. Centre the front L motor at X = {f - 16} mm and the rear one at X = {r + 16} mm. Both sockets face right, toward negative Y. Keep the deck centred at X = 0."
    )
    steps[2]["action"] = (
        f"Use two 1×16 beams (3703), studs up, row_f on the right. Count holes inward from each end. Front axle hole {a}, pins {a + 1} and {a + 3}, motor socket {a + 2}. Rear axle hole {b}, pins {b + 1} and {b + 3}, motor socket {b + 2}."
    )
    steps[3]["action"] = (
        f"Feed each pinion shaft through the right beam into its socket. Use hole {a + 2} from the front and hole {b + 2} from the rear. Seat each pinion 8.2 mm outboard of the right beam centreline."
    )
    steps[4]["action"] = (
        f"Insert the long axles from the left, front hole {a} at X = {f} mm and rear hole {b} at X = {r} mm. Centre both shafts at Y = −8 mm. Fit the 24-tooth gears on the socket side in line with the pinions."
    )
    return steps


def validate(frame, ms, home, insert=False):
    b, p = machine(frame, ms, home)
    r = inspect(p, task())
    require(r["ok"] and not r["warnings"] and sum(r["bom"].values()) == 31, "inventory or connections")
    require(b.wheelbase_mm == round(1000 * profile(p)["base"], 4), "wheelbase")
    if insert:
        require(len(screen(p, drawing(frame, p, r))["placements"]) == 31, "blocked access")
    return p


def approved(gate, frame):
    return tuple(
        t
        for t in SLOTS
        if gate[frame][str(t)]["judge"]["passed"]
        and all(v["held"] for v in gate[frame][str(t)]["stops"].values())
    )


def verify(gate, full=True):
    require(gate.keys() == AXLES.keys(), "missing layout")
    ids = {}
    with tempfile.TemporaryDirectory() as tmp:
        for frame, rows in gate.items():
            require(set(rows) == set(map(str, SLOTS)), "missing schedule")
            for t, row in rows.items():
                folder = Path(tmp) / frame / t
                p = (
                    validate(frame, int(t), folder, int(t) == BASE)
                    if full
                    else machine(frame, int(t), folder)[1]
                )
                ids[frame + "/" + t] = sha(p)
                j = row["judge"]
                check_binding(j, p, "ramp", 1)
                require(
                    j["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json")
                    and j["validate"]["ok"]
                    and not j["review_critical"]
                    and len(j["nudges"]) == 2
                    and all(not v.get("error") for v in [j["plain"], *j["nudges"]]),
                    "bad judge",
                )
                require(row["stops"].keys() == CHALLENGES.keys(), "missing stock condition")
                for v in row["stops"].values():
                    require(v["held"] == bool(v["complete"] and accepted(v)), "changed stop")
                    if v["window"]:
                        require(
                            v["window"]["samples"] == 501 and set(v["brakes"]) == {"motor_f", "motor_r"},
                            "incomplete reference",
                        )
            print("ADMISSION", frame, approved(gate, frame), flush=True)
    return ids


def acquire(frame):
    home = ROOT / "out/preload-gate" / frame
    results = {}
    for t in SLOTS:
        path = validate(frame, t, home / str(t), t == BASE)
        judge = official(path, "ramp", 1)
        # These are both L drives, with the same wheel instance names as B88.
        stops = {k: test_run(path, judge["sha256"], "B88", s) for k, s in CHALLENGES.items()}
        results[str(t)] = {"judge": judge, "stops": stops}
        print("MEASURE", frame, t, judge["passed"], [v["held"] for v in stops.values()], flush=True)
    emit("preload-gate", results)


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    g = cmd.add_mutually_exclusive_group()
    g.add_argument("--frame", choices=AXLES)
    g.add_argument("--merge", type=Path)
    g.add_argument("--static", action="store_true")
    a = cmd.parse_args()
    if a.frame:
        acquire(a.frame)
    elif a.merge:
        entries = {f: read(a.merge / ("preload-gate-" + f.lower() + ".json")) for f in AXLES}
        verify(entries)
        deposit(GATE, encode(entries) + b"\n")
    elif a.static:
        with tempfile.TemporaryDirectory() as tmp:
            for k in AXLES:
                p = validate(k, BASE, Path(tmp) / k, True)
                print(k, sha(p))
    else:
        verify(read(GATE))
