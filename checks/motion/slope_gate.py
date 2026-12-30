"""Compare a measured and a stock drawing without changing any simulator parameters."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from checks.containment import WHEELS, accepted, measure
from checks.motion.landmark_test import build
from checks.motion.records import emit
from checks.motion.window_gate import draft as raised
from forge.assembly import sequence
from forge.design import Build, inspect
from forge.insertion import screen
from forge.io import ROOT, digest, read, require, save, sha
from forge.physics import profile
from forge.repair.chassis import HERE
from forge.repair.kit import task
from robobuilder.core.obstacles import final_ramp_geometry

SLOPES = (180, 200, 220, 245, 265, 295)
STOCK = 300
INITIAL = 3050
TIMES = (2250, 2400, 2500, 2650, 2750, 2850, 2900, 3000, 3050, 3150, 3350)
FRAMES = {"G104": 104, "J96": 96}
CHALLENGES = {"nominal": [1.0, 0.0, 0.0], "offset": [1.0, 0.0, 0.001], "late": [1.0, 0.05, 0.0]}
GATE = HERE / "slope-gate.json"


def draft(frame, ms, folder):
    require(
        frame in FRAMES and type(ms) is int and ms in (*TIMES, 4050), "unknown timing study frame or slot"
    )
    b, p = raised("G104", ms, folder)
    if frame == "G104":
        return b, p
    d = read(p)
    d["name"] = "J96"
    for part in d["parts"]:
        if part["pos_mm"][0] < 0:
            part["pos_mm"][0] += 8
    return Build("pair", 96, "8:24"), save(p, d)


def dimensions(s):
    require(s in (STOCK, *SLOPES), "unregistered slope")
    g = final_ramp_geometry(s / 10)
    return {
        "angle": s / 10,
        "actual": g["slope_deg"],
        "crest_mm": round(g["plateau_x_m"] * 1000, 3),
        "rise_mm": round(g["rise_m"] * 1000, 3),
        "geometry": digest(g),
    }


def check_source(frame, p, b, full):
    d = read(p)
    r = inspect(p, task())
    require(r["ok"] and not r["warnings"] and sum(r["bom"].values()) == 31, "invalid drive")
    require(b.wheelbase_mm == FRAMES[frame] == round(1000 * profile(p)["base"], 5), "wrong span")
    require(
        d["name"] == frame and d["start_gap_mm"] == 25 and len(d["motor_program"]) == 2, "unrecognized setup"
    )
    if full:
        path = screen(p, sequence(d, b.family, r))
        require(len(path["placements"]) == 31, "missing clear path")
    return sha(p)


class Recorder:
    def __init__(self):
        self.points = []
        self.times = []

    def append(self, frame):
        if frame["t"] >= 0:
            self.points.append([frame["parts"][k][0] for k in WHEELS])
            self.times.append(frame["t"])


def gate_trial(path, s, setting):
    item = {**dimensions(s), "gate": setting}
    rig = build(path, item, "gate")
    c = Recorder()
    rig.record = c
    r = rig.run(t_max=10.0, fps=100, stop_on_result=False)
    complete = not r["diverged"] and r["t_end"] >= 9.999
    crossed = bool(r.get("crossed") or r.get("passed"))
    brakes = {e.split(":")[0]: float(t) for t, e in r["events"] if e in ("motor_f: brake", "motor_r: brake")}
    goal = r.get("reached_goal_s")
    window = (
        measure(
            np.array(c.points),
            np.array(c.times),
            goal,
            rig.ob.params["plateau_x_m"],
            rig.ob.params["rise_m"],
            brakes,
        )
        if complete
        else None
    )
    return {
        "complete": complete,
        "crossed": crossed,
        "held": bool(complete and accepted({"crossed": crossed, "window": window})),
        "goal_s": goal,
        "failure": r.get("failure"),
        "brakes": brakes,
        "window": window,
    }


def slots(screening, term):
    require(term in ("crossed", "held"), "unknown screen")
    return [t for t in TIMES if all(v["complete"] and v[term] for v in screening[str(t)]["runs"].values())]


def gate(home, s):
    table = {
        "drawing": dimensions(s),
        "parameters": sha(ROOT / "robobuilder/sim/params/learned.json"),
        "frames": {},
    }
    for frame in FRAMES:
        row = {}
        for t in TIMES:
            b, path = draft(frame, t, home / frame / str(t))
            identity = check_source(frame, path, b, t == INITIAL)
            trials = {n: gate_trial(path, s, h) for n, h in CHALLENGES.items()}
            row[str(t)] = {"sha256": identity, "runs": trials}
            print(
                "MEASURE", frame, t, [int(x["crossed"]) + int(x["held"]) for x in trials.values()], flush=True
            )
        table["frames"][frame] = row
        print("ELIGIBLE", frame, slots(row, "crossed"), slots(row, "held"), flush=True)
    save(home / "gate.json", table)
    emit("slope-gate", table)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--grade", type=int, choices=(STOCK, *SLOPES), required=True)
    p.add_argument("--out", type=Path, default=ROOT / "out/slope-qualification")
    a = p.parse_args()
    gate(a.out / str(a.grade), a.grade)
