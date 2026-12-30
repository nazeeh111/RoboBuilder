"""Frozen matched intervention after a failed camera run. No fabrication or hardware calls."""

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
from checks.motion.window_gate import FRAMES, TABLE, approved, draft
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.chassis import HERE
from forge.repair.event import check_proof
from forge.repair.landmark import Landmark, decide
from forge.repair.span import ALLOWED, INITIAL
from forge.repair.window import USUAL, choose, live_time
from robobuilder.core.obstacles import final_ramp_geometry

ANGLES = (23, 26, 28, 32, 33, 35)
FIRST = HERE / "window-first.json"
RETRY = HERE / "window-retry.json"
MODEL = HERE / "window-fit.json"
ARMS = ("unchanged", "first_film", "prior_live", "live", "selective")


def plan():
    rows = {}
    for a in ANGLES:
        geo = final_ramp_geometry(a)
        crest = round(geo["plateau_x_m"] * 1000, 3)
        cases = shuffled(8, "window-v1/" + str(a), [v for v in LIMITS for _ in range(2)])
        for i, values in enumerate(cases):
            for frame, span in FRAMES.items():
                rows[f"{a}/{i:02d}/{frame}"] = {
                    "angle": a,
                    "index": i,
                    "mirrored": bool(i % 2),
                    "span_mm": span,
                    "crest_mm": crest,
                    "line_mm": 5 * Landmark(span, crest).threshold,
                    "frame": frame,
                    "first": list(values[::2]),
                    "retry": list(values[1::2]),
                }
    require(len(rows) == 144, "unexpected draw count")
    return rows


def lock():
    files = (
        *SOURCES,
        "forge/repair/window.py",
        "checks/motion/window_gate.py",
        "checks/motion/window_fit.py",
        "checks/motion/window_test.py",
        "study/motion/WINDOW_PLAN.md",
    )
    return {
        "sources": {k: sha(ROOT / k) for k in files},
        "plan": digest(plan()),
        "gate": sha(TABLE),
        "rule": sha(MODEL),
        "parameters": sha(ROOT / "robobuilder/sim/params/learned.json"),
        "physical_trials": 0,
        "physical_pass": None,
    }


def choices(x, span, crest, cutoff, slots):
    # Only visible motion, two drawing dimensions, approved slots and one trained integer.
    event = decide(span, crest, x)
    first = choose(event, 33, slots)
    selective = choose(event, cutoff, slots)
    return {
        "unchanged": INITIAL,
        "first_film": first["time_ms"],
        "prior_live": "prior_live",
        "live": "live",
        "selective": {"measure": "live", "patch": "first_film", "stop": "first_film"}[selective["mode"]],
    }


class Stream(Sink):
    """The original sensor stops after a single event. Change only the command compiler."""

    def __init__(self, sim, camera, slots):
        # Pass a fixed time to suppress the original schedule writer.
        super().__init__(sim, fixed=4050, reader_factory=lambda _: Optical(camera))
        self.slots = slots
        self.issued = None

    def append(self, frame):
        before = self.decision
        super().append(frame)
        if before is not None or self.decision is None or self.slots is None:
            return
        t = live_time(self.decision, self.slots)
        if t is not None:
            require(self.sim._fired == {0} and t / 1000 - self.moment >= 0.124, "late change")
            self.sim.design.motor_program[-1]["t"] = t / 1000
            self.issued = t


def trial(folder, item, stage, gate, action):
    if action is None:
        return {"skipped": "no valid marker", "held": False}
    frame = item["frame"]
    dynamic = action in ("prior_live", "live")
    slots = (approved(gate, frame) if action == "live" else USUAL) if dynamic else None
    fixed = None if dynamic else action
    require(gate[frame][str(fixed or 4050)]["passed"], "unapproved request")
    _, path = draft(frame, fixed or 4050, folder / "initial")
    sim = build(path, item, stage)
    sink = Stream(sim, config(item, stage), slots)
    sim.record = sink
    try:
        r = sim.run(t_max=10.0, stop_on_result=False, fps=200)
    finally:
        sink.close()
    event = decide(item["span_mm"], item["crest_mm"], sink.trace)
    require(sink.decision == event or event["reason"] == "incomplete", "optical decision mismatch")
    ms = fixed or sink.issued
    require(not dynamic or ms == live_time(event, slots), "unreproducible time")
    entry = {
        "x": sink.trace,
        "event": event,
        "at_s": sink.moment,
        "fixed_ms": fixed,
        "ms": ms,
        "brakes": {
            e.split(":")[0]: float(t) for t, e in r["events"] if e in ("motor_f: brake", "motor_r: brake")
        },
        "held": False,
        "window": None,
        "crossed": bool(r.get("crossed") or r.get("passed")),
        "goal_s": r.get("reached_goal_s"),
        "end_s": r["t_end"],
        "diverged": bool(r["diverged"]),
        "qualified": bool(ms),
    }
    if ms is not None:
        _, p = draft(frame, ms, folder / "selected")
        check_proof(str(ms), p, gate[frame][str(ms)])
        entry["design_sha256"] = sha(p)
        require(sim.design.motor_program == read(p)["motor_program"], "wrong motor file")
        if not r["diverged"] and r["t_end"] >= 9.999:
            entry["window"] = measure(
                np.array(sink.positions),
                np.array(sink.times),
                entry["goal_s"],
                sim.ob.params["plateau_x_m"],
                sim.ob.params["rise_m"],
                entry["brakes"],
            )
            entry["held"] = bool((not dynamic or event["reason"] == "crossing") and accepted(entry))
    return entry


def run(stage, folder, angle=None):
    gate = read(TABLE)
    cutoff = read(MODEL)["selected"]["cutoff"]
    result = {
        "lock": lock(),
        "excluded": [k for k in FRAMES if not all(gate[k][str(t)]["passed"] for t in ALLOWED)],
        "runs": {},
    }
    if stage == "retry":
        require(
            subprocess.check_output(["git", "show", "HEAD:study/motion/window-first.json"], cwd=ROOT)
            == FIRST.read_bytes(),
            "uncommitted first trials",
        )
        first = read(FIRST)
        require(
            first["lock"] == result["lock"] and first["excluded"] == result["excluded"],
            "study changed after first runs",
        )
        result["first_sha256"] = sha(FIRST)
    for name, item in plan().items():
        key = item["frame"]
        if key in result["excluded"] or (angle is not None and item["angle"] != angle):
            continue
        out = folder / name

        def propose(xs, item=item, key=key):
            return choices(xs, item["span_mm"], item["crest_mm"], cutoff, approved(gate, key))

        if stage == "first":
            r = trial(out, item, stage, gate, INITIAL)
            r["actions"] = propose(r["x"])
            print("MEASURE first", name, r["held"], flush=True)
        else:
            initial = first["runs"][name]
            if initial["held"]:
                continue
            what = propose(initial["x"])
            require(what == initial["actions"], "proposal mismatch")
            r = {arm: trial(out / arm, item, stage, gate, what[arm]) for arm in ARMS[:-1]}
            # The precommitted policy selects an entire static or live trajectory.
            # No access to a second trial or to an unchosen trajectory's outcome.
            r["selective"] = what["selective"]
            print("MEASURE retry", name, r["selective"], flush=True)
        result["runs"][name] = r
    save(folder / "results.json", result)
    emit("window-" + stage, result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("first", "retry"))
    p.add_argument("--out", type=Path)
    p.add_argument("--angle", type=int, choices=ANGLES)
    a = p.parse_args()
    run(a.stage, a.out or ROOT / ("out/window-" + a.stage), a.angle)
