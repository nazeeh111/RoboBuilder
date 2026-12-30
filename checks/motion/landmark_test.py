"""Matched RGB restarts on new, custom ramp specifications. No device or network access."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import numpy as np

from checks.containment import accepted, measure
from checks.motion.brake import shuffled
from checks.motion.landmark_gate import GATE
from checks.motion.online import Reader, Sink, calibration
from checks.motion.records import emit
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.chassis import HERE
from forge.repair.event import check_proof
from forge.repair.landmark import Landmark, decide, fixed_from_clip
from forge.repair.span import INITIAL, SPAN, draft
from robobuilder.core.obstacles import F_HALF, F_RAMP_PLATEAU_L, final_ramp_geometry

ANGLES = (24, 27, 31, 34)
FIRST = HERE / "landmark-first.json"
RETRY = HERE / "landmark-retry.json"
LIMITS = [(0.93, 1.13), (0, 0.125), (-0.0015, 0.0015), (-1, 1), (-0.01, 0.01)]
ARMS = ("unchanged", "first_film", "live")
SOURCES = (
    "forge/repair/landmark.py",
    "forge/repair/span.py",
    "forge/repair/latch.py",
    "checks/motion/rgb_worker.py",
    "checks/motion/landmark_rgb.py",
    "checks/motion/online.py",
    "checks/motion/landmark_test.py",
    "study/motion/LANDMARK_PLAN.md",
)


def plan():
    rows = {}
    for angle in ANGLES:
        geometry = final_ramp_geometry(angle)
        crest = round(1000 * geometry["plateau_x_m"], 3)
        for i, values in enumerate(
            shuffled(16, "landmark-v1/" + str(angle), [v for v in LIMITS for _ in range(2)])
        ):
            for name, span in SPAN.items():
                rows[f"{angle}/{i:02d}/{name}"] = {
                    "angle": angle,
                    "index": i,
                    "frame": name,
                    "span_mm": span,
                    "crest_mm": crest,
                    "line_mm": 5 * Landmark(span, crest).threshold,
                    "mirrored": bool(i % 2),
                    "first": list(values[::2]),
                    "retry": list(values[1::2]),
                }
    require(len(rows) == 128, "incomplete draws")
    return rows


def lock():
    return {
        "sources": {f: sha(ROOT / f) for f in SOURCES},
        "settings": digest(plan()),
        "gate_sha256": sha(GATE),
        "parameters": sha(ROOT / "robobuilder/sim/params/learned.json"),
        "physical_trials": 0,
        "physical_success": None,
    }


def config(item, stage):
    pixel, frac = item[stage][3:]
    m = calibration()
    origin = 320 * m["origin_fraction"]
    return {
        **m,
        "span_mm": item["span_mm"],
        "crest_mm": item["crest_mm"],
        "direction": "left" if item["mirrored"] else "right",
        "origin_fraction": ((319 - origin if item["mirrored"] else origin) + pixel) / 320,
        "pixels_per_m": m["pixels_per_m"] * (1 + frac),
    }


class Optical(Reader):
    def __init__(self, cfg):
        super().__init__(cfg, landmark=True)
        self.reverse = cfg["direction"] == "left"

    def push(self, rgb):
        return super().push(rgb[:, ::-1] if self.reverse else rgb)


def build(path, item, stage):
    from robobuilder.sim.csim import CrossSim, Params
    from robobuilder.sim.run import load_params

    p, src = load_params()
    require(sha(src) == sha(ROOT / "robobuilder/sim/params/learned.json"), "wrong calibration file")
    power, delay, lateral = item[stage][:3]
    for k in ("m_stall_nm", "l_stall_nm", "m_no_load_rad_s", "servo_torque_nm", "servo_w0_rad_s"):
        p[k] = float(p.get(k, getattr(Params(), k))) * power
    p["program_late_s"] = float(p.get("program_late_s", 0)) + delay
    sim = CrossSim(str(path), "ramp", 1, p, spec=(item["angle"], "rubber_mat"))
    require(
        F_RAMP_PLATEAU_L == 0.352
        and F_HALF == 0.152
        and abs(1000 * sim.ob.params["plateau_x_m"] - item["crest_mm"]) < 1e-6,
        "course mismatch",
    )
    sim.world = {k: (pos + np.array([0.0, lateral, 0.0]), q) for k, (pos, q) in sim.world.items()}
    sim._build()
    return sim


def usable(event, fixed):
    return fixed is not None or event["reason"] == "crossing"


def trial(folder, item, stage, gate, fixed):
    frame = item["frame"]
    if fixed is not None and not gate[str(fixed)]["passed"]:
        return {"skipped": "unqualified", "held": False, "fixed_ms": fixed}
    _, p = draft(frame, fixed or 4050, folder / "stage")
    sim = build(p, item, stage)
    cfg = config(item, stage)
    sink = Sink(sim, fixed=fixed, reader_factory=lambda _: Optical(cfg))
    sim.record = sink
    try:
        r = sim.run(t_max=10.0, stop_on_result=False, fps=200)
    finally:
        sink.close()
    event = decide(item["span_mm"], item["crest_mm"], sink.trace)
    require(
        sink.decision == event or (sink.decision is None and event["reason"] == "incomplete"),
        "different optical decision",
    )
    require(event["frame"] + 1 == len(sink.trace), "future sample")
    ms = fixed or event["brake_ms"]
    result = {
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
        "qualified": bool(ms and gate[str(ms)]["passed"]),
    }
    if ms:
        _, path = draft(frame, ms, folder / "actual")
        result["design_sha256"] = sha(path)
        require(
            result["design_sha256"] == gate[str(ms)]["sha256"]
            and sim.design.motor_program == read(path)["motor_program"],
            "unexpected physical program",
        )
        if result["qualified"]:
            check_proof(str(ms), path, gate[str(ms)])
        if not result["diverged"] and result["end_s"] >= 9.999:
            result["window"] = measure(
                np.array(sink.positions),
                np.array(sink.times),
                result["goal_s"],
                sim.ob.params["plateau_x_m"],
                sim.ob.params["rise_m"],
                result["brakes"],
            )
            result["held"] = bool(result["qualified"] and usable(event, fixed) and accepted(result))
    return result


def choices(track, span_mm, crest_mm):
    # No trial verdict, setting, file identity or retry recording enters this function.
    event = decide(span_mm, crest_mm, track)
    return {"unchanged": INITIAL, "first_film": fixed_from_clip(event), "live": "trigger"}


def run(stage, folder, angle=None):
    require(stage in ("first", "retry"), "choose first or retry")
    gate = read(GATE)
    result = {
        "lock": lock(),
        "excluded": [key for key in SPAN if not gate[key][str(INITIAL)]["passed"]],
        "runs": {},
    }
    if stage == "retry":
        committed = subprocess.check_output(
            ["git", "show", "HEAD:study/motion/landmark-first.json"], cwd=ROOT
        )
        require(committed == FIRST.read_bytes(), "first observations must already be committed")
        first = read(FIRST)
        require(
            first["lock"] == result["lock"] and first["excluded"] == result["excluded"],
            "changed restart policy",
        )
        result["first_sha256"] = sha(FIRST)
    for name, item in plan().items():
        key = item["frame"]
        if key in result["excluded"] or (angle is not None and item["angle"] != angle):
            continue
        out = folder / name
        if stage == "first":
            entry = trial(out, item, stage, gate[key], INITIAL)
            entry["actions"] = choices(entry["x"], item["span_mm"], item["crest_mm"])
            print("MEASURE FIRST", name, len(entry["x"]), entry["held"], flush=True)
        else:
            prior = first["runs"][name]
            if prior["held"]:
                continue
            require(
                prior["actions"] == choices(prior["x"], item["span_mm"], item["crest_mm"]),
                "different candidate",
            )
            entry = {}
            for arm in ARMS:
                fixed = prior["actions"][arm]
                if fixed is None:
                    row = {"skipped": "no proposal", "held": False, "fixed_ms": None}
                else:
                    row = trial(out / arm, item, stage, gate[key], None if fixed == "trigger" else fixed)
                entry[arm] = row
            print("MEASURE RETRY", name, [entry[k]["held"] for k in ARMS], flush=True)
        result["runs"][name] = entry
    save(folder / "runs.json", result)
    emit("landmark-" + stage, result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("first", "retry"))
    p.add_argument("--out", type=Path)
    p.add_argument("--angle", type=int, choices=ANGLES, help="one independent shard of the same experiment")
    a = p.parse_args()
    run(a.stage, a.out or ROOT / ("out/landmark-" + a.stage), a.angle)
