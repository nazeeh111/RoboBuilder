"""Measured course acquisition. Committed commissioning choices precede independent challenge runs."""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from checks.motion.beam_record import unpack as positions
from checks.motion.beam_test import BOUNDS, packed
from checks.motion.brake import shuffled
from checks.motion.mount_test import make_item
from checks.motion.preload_gate import AXLES, GATE, verify
from checks.motion.preload_report import margin, verify_trial
from checks.motion.preload_test import FILES, trial
from checks.motion.records import emit
from forge.io import ROOT, read, require, sha
from forge.repair.chassis import HERE
from forge.repair.commission import ANGLES, FRAMES, PROGRAMS, drawing

CHOICES = HERE / "commission-choices.json"
SOURCES = (
    *FILES,
    "forge/repair/commission.py",
    "checks/motion/commission_bank.py",
    "study/motion/COMMISSION_PLAN.md",
    "examples/landing.json",
    "checks/motion/preload_report.py",
    "checks/motion/beam_record.py",
)
DESIGN = [
    [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.25, 40.0],
    [0.96, 0.02, 0.001, 1.0, -0.01, 0.5, 1.19, 38.0],
    [1.09, 0.06, -0.001, -1.0, 0.01, -0.5, 1.34, 42.0],
]


def lock():
    return {k: sha(ROOT / k) for k in SOURCES}


def conditions(angle, challenge):
    return shuffled(6, "commission-v1/" + str(angle), list(BOUNDS)) if challenge else DESIGN


def item(angle, name, i, values):
    f, r = AXLES[name]
    template = make_item(angle, "D112", i, [x for v in values for x in (v, v)])
    return {**template, "frame": name, "span_mm": f - r}


def expected(angle, frames, challenge):
    return {
        "format": "commission-acquisition-1",
        "sources": lock(),
        "drawing": drawing(angle),
        "challenge": challenge,
        "conditions": conditions(angle, challenge),
        "frames": list(frames),
        "choices": sha(CHOICES) if challenge else None,
        "physical_trials": 0,
        "physical_pass": None,
    }


def acquire(angle, frames=FRAMES, challenge=False):
    require(frames and set(frames) <= set(FRAMES), "unsupported candidate list")
    if challenge:
        require(
            angle in ANGLES
            and tuple(frames) == FRAMES
            and subprocess.check_output(
                ["git", "show", "HEAD:study/motion/commission-choices.json"], cwd=ROOT
            )
            == CHOICES.read_bytes(),
            "commit the decisions first",
        )
    meta = expected(angle, frames, challenge)
    rows = {}
    traces = {}
    verify(read(GATE), full=False)
    with tempfile.TemporaryDirectory() as tmp:
        for name in frames:
            groups = rows[name] = {mode: [] for mode in PROGRAMS}
            for i, v in enumerate(meta["conditions"]):
                info = item(angle, name, i, v)
                for mode, action in PROGRAMS.items():
                    r, raw = trial(Path(tmp) / name / str(i) / mode, info, "retry", action)
                    if raw:
                        token = hashlib.sha256(raw).hexdigest()
                        traces[token] = packed(raw)
                        r["poses"] = token
                    groups[mode].append(r)
                print("INSPECTED", angle, name, i, flush=True)
    return {**meta, "runs": rows}, traces


def summarize(r, info, traces):
    last = None
    if r["window"]:
        _, p = positions(traces[r["poses"]], r["poses"])
        q = p[-101:] * 1000
        x = q[:, :, 0] - info["crest_mm"]
        last = round(min(float(x.min()), 352 - float(x.max()), 152 - float(np.abs(q[:, :, 1]).max())), 5)
    strict = margin(r, info, traces)
    if strict:
        reason = "extra margin"
    elif r["diverged"]:
        reason = "solver failure"
    elif not r["crossed"]:
        reason = r.get("failure") or "short"
    elif not r["window"]:
        reason = "no support interval"
    elif not r["held"]:
        reason = "crossing without a hold"
    else:
        reason = "insufficient final clearance or height"
    return {
        "time_ms": r["ms"],
        "held": r["held"],
        "strict": strict,
        "crossed": r["crossed"],
        "margin": last,
        "reason": reason,
        "design_sha256": r["design_sha256"],
        "brakes_s": r["brakes"],
        "poses_sha256": r.get("poses"),
    }


def validate(angle, frames, challenge, data, traces, ids=None):
    meta = expected(angle, frames, challenge)
    require(
        {k: v for k, v in data.items() if k != "runs"} == meta and set(data["runs"]) == set(frames),
        "different simulation inputs",
    )
    used = set()
    if ids is None:
        ids = verify(read(GATE), full=False)
    reports = {}
    for name in frames:
        results = reports[name] = {}
        group = data["runs"][name]
        require(group.keys() == PROGRAMS.keys(), "incomplete menu")
        for mode, action in PROGRAMS.items():
            summary = results[mode] = []
            for i, (row, val) in enumerate(zip(group[mode], meta["conditions"], strict=True)):
                info = item(angle, name, i, val)
                verify_trial(info, row, "retry", action, ids, traces, used)
                summary.append(summarize(row, info, traces))
    require(used == traces.keys(), "unaccounted trajectories")
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("screen", "challenge"))
    parser.add_argument("--angle", required=True, choices=ANGLES, type=int)
    options = parser.parse_args()
    challenge = options.stage == "challenge"
    data, records = acquire(options.angle, FRAMES, challenge)
    validate(options.angle, FRAMES, challenge, data, records)
    emit("commission-" + options.stage, data)
    emit("record-" + options.stage, records)
