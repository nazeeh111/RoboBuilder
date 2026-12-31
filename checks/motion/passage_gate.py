"""Post-study exact stock checks for the dry landing viewer. No changes to experimental credit."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import numpy as np

from checks.containment import accepted, measure, rig
from checks.motion.beam_record import deposit
from checks.motion.records import emit
from checks.motion.slope_gate import CHALLENGES
from forge.design import inspect
from forge.io import ROOT, encode, read, require, save, sha
from forge.judge import check_binding, official
from forge.repair.bare_frame import WHEELS, robot
from forge.repair.beam import TIMES
from forge.repair.chassis import HERE
from forge.repair.kit import task
from forge.repair.mount_parts import design

FRAMES = ("B88", "D112", "SF104")
BATCHES = tuple(range(12))
GATE = HERE / "passage-gate.json"


def large(frame, ms, home):
    require(frame in FRAMES and ms in TIMES, "wrong source or timer")
    return design(frame, False, 6, ms, home) if frame == "SF104" else robot(frame, ms, home)


def group(n):
    return FRAMES[n // 4], TIMES[4 * (n % 4) : 4 * (n % 4 + 1)]


def test_run(path, signature, frame, setting):
    sim = rig(path, signature, setting)
    result = sim.run(t_max=10.0, stop_on_result=False, fps=100)
    complete = not result["diverged"] and result["t_end"] >= 9.999
    fields = WHEELS["B88" if frame == "B88" else "D112"]
    positions = np.array([[f["parts"][name][0] for name in fields] for f in sim.record])
    times = np.array([f["t"] for f in sim.record])
    brakes = {e.split(":")[0]: float(t) for t, e in result["events"] if e.endswith(": brake")}
    aliases = {"front_motor": "motor_f", "rear_motor": "motor_r"}
    normalized = {aliases.get(k, k): v for k, v in brakes.items()}
    goal = result.get("reached_goal_s")
    contents = (
        measure(positions, times, goal, sim.ob.params["plateau_x_m"], sim.ob.params["rise_m"], normalized)
        if complete
        else None
    )
    row = {
        "complete": bool(complete),
        "crossed": bool(result.get("crossed") or result.get("passed")),
        "failure": result.get("failure"),
        "brakes": brakes,
        "goal_s": goal,
        "window": contents,
    }
    row["held"] = bool(complete and accepted(row))
    return row


def run(home, n):
    frame, times = group(n)
    records = {}
    for t in times:
        _, p = large(frame, t, home / str(t))
        r = inspect(p, task())
        require(r["ok"] and not r["warnings"] and sum(r["bom"].values()) == 31, "nonconforming machine")
        proof = official(p, "ramp", 1)
        trials = {key: test_run(p, proof["sha256"], frame, s) for key, s in CHALLENGES.items()}
        records[str(t)] = {"judge": proof, "stops": trials}
        print("MEASURE", frame, t, proof["passed"], [r["held"] for r in trials.values()], flush=True)
    save(home / "results.json", records)
    emit("passage-gate", records)


def verify(bank):
    require(bank.keys() == set(FRAMES), "incomplete frame set")
    params = sha(ROOT / "robobuilder/sim/params/learned.json")
    with tempfile.TemporaryDirectory() as scratch:
        for name, rows in bank.items():
            require(rows.keys() == set(map(str, TIMES)), "incomplete time slots")
            for t, r in rows.items():
                _, p = large(name, int(t), Path(scratch) / name / t)
                proof = r["judge"]
                check_binding(proof, p, "ramp", 1)
                require(
                    proof["params_sha256"] == params
                    and proof["validate"]["ok"]
                    and not proof["review_critical"]
                    and len(proof["nudges"]) == 2
                    and all(not v.get("error") for v in [proof["plain"], *proof["nudges"]]),
                    "reference run issue",
                )
                require(r["stops"].keys() == CHALLENGES.keys(), "missing conditions")
                for stop in r["stops"].values():
                    w = stop["window"]
                    require(stop["held"] == bool(stop["complete"] and accepted(stop)), "different verdict")
                    if w:
                        require(
                            stop["complete"]
                            and stop["goal_s"] is not None
                            and len(w["edge_10hz_mm"]) == 51
                            and w["samples"] == 501
                            and abs(w["end_s"] - w["start_s"] - 5) < 0.001,
                            "bad stop window",
                        )
                        names = {"motor_f", "motor_r"} if name == "B88" else {"rear_motor", "front_motor"}
                        require(
                            w["brakes_in_time"]
                            == (
                                stop["brakes"].keys() == names
                                and max(stop["brakes"].values()) <= stop["goal_s"] + 4
                            ),
                            "incorrect brake credit",
                        )
            print(
                name,
                "stock passed",
                [int(t) for t, row in rows.items() if row["judge"]["passed"]],
                "all holds",
                [int(t) for t, row in rows.items() if all(s["held"] for s in row["stops"].values())],
            )


def merge(folder):
    bank = {k: {} for k in FRAMES}
    for i in BATCHES:
        f, t = group(i)
        part = read(folder / f"passage-gate-{i}.json")
        require(set(part) == set(map(str, t)), "wrong times")
        bank[f].update(part)
    verify(bank)
    deposit(GATE, encode(bank) + b"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--batch", type=int, choices=BATCHES)
    p.add_argument("--shards", type=Path)
    a = p.parse_args()
    if a.batch is not None:
        run(ROOT / "out/passage-check" / str(a.batch), a.batch)
    elif a.shards:
        merge(a.shards)
    else:
        verify(read(GATE))
