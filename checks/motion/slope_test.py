"""Draw hidden restarts, deposit first-film proposals and compare reference-course screens."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import numpy as np

from checks.containment import accepted, measure
from checks.motion.brake import shuffled
from checks.motion.landmark_test import LIMITS, SOURCES, Optical, build, config
from checks.motion.online import Sink
from checks.motion.records import emit
from checks.motion.slope_gate import (
    FRAMES,
    GATE,
    INITIAL,
    SLOPES,
    STOCK,
    dimensions,
    draft,
    slots,
)
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.chassis import HERE
from forge.repair.landmark import Landmark, decide
from forge.repair.slope import adjacent, release

FIRST = HERE / "slope-first.json"
RETRY = HERE / "slope-retry.json"
RULES = ("stock_crossed", "actual_crossed", "stock_held", "actual_held")
ARMS = ("unchanged", "direct", *RULES)


def plan():
    data = {}
    for s in SLOPES:
        geometry = dimensions(s)
        # GATE pins the full native-precision record. Do not hash libm
        # roundoff twice when comparing generated settings across platforms.
        del geometry["geometry"]
        values = shuffled(8, "screen-v1/" + str(s), [v for v in LIMITS for _ in range(2)])
        for index, draw in enumerate(values):
            for frame, span in FRAMES.items():
                data[f"{s}/{index:02d}/{frame}"] = {
                    **geometry,
                    "s": s,
                    "frame": frame,
                    "span_mm": span,
                    "line_mm": 5 * Landmark(span, geometry["crest_mm"]).threshold,
                    "index": index,
                    "mirrored": bool(index % 2),
                    "first": list(draw[::2]),
                    "retry": list(draw[1::2]),
                }
    return data


def lock():
    paths = (
        *SOURCES,
        "checks/motion/slope_gate.py",
        "checks/motion/slope_test.py",
        "forge/repair/slope.py",
        "study/motion/SLOPE_PLAN.md",
    )
    return {
        "drawing_check": sha(GATE),
        "settings": digest(plan()),
        "files": {k: sha(ROOT / k) for k in paths},
        "params": sha(ROOT / "robobuilder/sim/params/learned.json"),
        "physical_trials": 0,
        "physical_pass": None,
    }


def library(gate, frame, s):
    return {
        rule: slots(gate[str(STOCK if rule.startswith("stock") else s)]["frames"][frame], rule.split("_")[1])
        for rule in RULES
    }


def proposal(readings, span, crest, bank):
    event = decide(span, crest, readings)
    return {"unchanged": INITIAL, "direct": adjacent(event), **bank}


class Adaptive(Sink):
    def __init__(self, sim, camera, permitted):
        super().__init__(sim, fixed=4050, reader_factory=lambda _: Optical(camera))
        self.allowed = permitted
        self.chosen = None

    def append(self, pose):
        previous = self.decision
        super().append(pose)
        if self.allowed is None or previous is not None or self.decision is None:
            return
        t = release(self.decision, self.allowed)
        if t is not None:
            require(
                t in self.allowed and t / 1000 - self.moment >= 0.124 and self.sim._fired == {0},
                "late or untested brake",
            )
            self.sim.design.motor_program[-1]["t"] = t / 1000
            self.chosen = t


def trial(home, item, stage, action):
    if not action:
        return {"held": False, "omitted": "empty menu" if action == [] else "invalid first measurement"}
    dynamic = type(action) is list
    original = 4050 if dynamic else action
    _, p = draft(item["frame"], original, home / "begin")
    sim = build(p, item, stage)
    sink = Adaptive(sim, config(item, stage), action if dynamic else None)
    sim.record = sink
    try:
        r = sim.run(t_max=10.0, stop_on_result=False, fps=200)
    finally:
        sink.close()
    event = decide(item["span_mm"], item["crest_mm"], sink.trace)
    require(
        event == sink.decision or (sink.decision is None and event["reason"] == "incomplete"),
        "observation mismatch",
    )
    ms = sink.chosen if dynamic else original
    require(not dynamic or ms == release(event, action), "clock mismatch")
    brakes = {e.split(":")[0]: float(t) for t, e in r["events"] if e in ("motor_f: brake", "motor_r: brake")}
    complete = not r["diverged"] and r["t_end"] >= 9.999
    goal = r.get("reached_goal_s")
    window = (
        measure(
            np.array(sink.positions),
            np.array(sink.times),
            goal,
            sim.ob.params["plateau_x_m"],
            sim.ob.params["rise_m"],
            brakes,
        )
        if complete
        else None
    )
    _, final = draft(item["frame"], ms or 4050, home / "actual")
    require(sim.design.motor_program == read(final)["motor_program"], "unverified command")
    row = {
        "x": sink.trace,
        "event": event,
        "at_s": sink.moment,
        "ms": ms,
        "design_sha256": sha(final),
        "complete": complete,
        "diverged": bool(r["diverged"]),
        "crossed": bool(r.get("crossed") or r.get("passed")),
        "goal_s": goal,
        "brakes": brakes,
        "window": window,
    }
    row["held"] = bool(ms and complete and accepted(row))
    return row


def run(home, s, stage):
    g = read(GATE)
    excluded = [k for k in FRAMES if INITIAL not in slots(g[str(STOCK)]["frames"][k], "crossed")]
    result = {"lock": lock(), "excluded": excluded, "runs": {}}
    if stage == "retry":
        require(
            subprocess.check_output(["git", "show", "HEAD:study/motion/slope-first.json"], cwd=ROOT)
            == FIRST.read_bytes(),
            "uncommitted selections",
        )
        first = read(FIRST)
        require(first["lock"] == lock() and first["excluded"] == excluded, "changed selection or gate")
        result["first_sha256"] = sha(FIRST)
    for key, item in plan().items():
        if item["frame"] in excluded or (s is not None and s != item["s"]):
            continue
        bank = library(g, item["frame"], item["s"])
        if stage == "first":
            v = trial(home / key, item, stage, INITIAL)
            v["actions"] = proposal(v["x"], item["span_mm"], item["crest_mm"], bank)
        else:
            origin = first["runs"][key]
            if origin["held"]:
                continue
            actions = proposal(origin["x"], item["span_mm"], item["crest_mm"], bank)
            require(origin["actions"] == actions, "different intervention")
            # Cache only byte-identical policies on exactly this restart.
            # All arms pay the full logical cost even on a cache hit.
            v = {}
            cache = {}
            for arm, choice in actions.items():
                token = digest(choice)
                if token not in cache:
                    cache[token] = trial(home / key / arm, item, stage, choice)
                v[arm] = cache[token]
        print("MEASURE", stage, key, flush=True)
        result["runs"][key] = v
    save(home / "results.json", result)
    emit("slope-" + stage, result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("first", "retry"))
    p.add_argument("--grade", type=int, choices=SLOPES)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    run(a.out or ROOT / ("out/slope-" + a.stage), a.grade, a.stage)
