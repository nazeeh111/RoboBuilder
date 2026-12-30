"""Recover the optical controls and independent stop verdicts from the paired simulations."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from checks.containment import accepted
from checks.motion.brake import full_cases, tagged
from checks.motion.online import PROGRAM, SENSOR, calibration, held_out
from checks.motion.stop_report import contrast
from forge.io import ROOT, digest, read, require, save, sha
from forge.lab import MARK
from forge.repair.chassis import HERE
from forge.repair.event import check_proof, read_clip
from forge.repair.kit import construct
from forge.repair.latch import observe


def verify_actions(r):
    require(
        r["trigger"] == sha(SENSOR) and r["reader"] == sha(PROGRAM) and calibration() == r["camera"],
        "different client",
    )
    require(
        r["trials"].keys() == full_cases().keys() and r["novel"].keys() == held_out().keys(),
        "missing paired simulation",
    )
    proofs = read(HERE / "brake-picks.json")["qualifications"]

    def check(name, run, fixed=None):
        sampled = run["x"]
        action = observe(iter(sampled))
        require(
            run["event"] == action and action["frame"] + 1 == len(sampled) and run["fixed_ms"] == fixed,
            "post-decision samples or different trigger",
        )
        require(abs(run["at_s"] - action["frame"] * 0.125) < 0.001, "missing camera frame")
        ms = fixed or action["brake_ms"]
        if ms is None:
            require(not run["held"], "missing action counted")
            return
        require(run["held"] == accepted(run), "different stopping endpoint")
        require(fixed is not None or ms / 1000 - run["at_s"] >= 0.124, "late trigger")
        require(not run["held"] or not run["diverged"], "diverged run credited")
        with tempfile.TemporaryDirectory() as tmp:
            _, file = construct(tagged(ms), Path(tmp))
            check_proof(str(ms), file, proofs[str(ms)])
            require(sha(file) == run["design_sha256"], "different timeline")
        if run["held"]:
            brakes = run["brakes"]
            require(
                set(brakes) == {"motor_f", "motor_r"} and min(brakes.values()) >= ms / 1000,
                "wrong brake instant",
            )
            require(run["window"]["samples"] == 501, "incomplete hold")

    for key, v in r["trials"].items():
        check(key, v)
    check("mask", r["mask"])
    require(
        r["mask"]["event"] == {"frame": 3, "reason": "invalid marker", "brake_ms": None}, "no dropout guard"
    )
    check("timer", r["fixed_preview"], 3850)
    require(r["fixed_preview"]["x"] == r["trials"]["nominal"]["x"], "different simultaneous approach")
    for key, pair in r["novel"].items():
        require(
            set(pair) == {"event", "timer"} and pair["event"]["x"] == pair["timer"]["x"],
            "different paired video evidence",
        )
        check(key, pair["event"])
        check(key, pair["timer"], 3050)


def audit(directory=HERE):
    r = read(directory / "online.json")
    verify_actions(r)
    fresh = r["novel"]
    event = {k: v["event"]["held"] for k, v in fresh.items()}
    timer = {k: v["timer"]["held"] for k, v in fresh.items()}
    result = {
        "settings": len(fresh),
        "feedback": sum(event.values()),
        "timer": sum(timer.values()),
        "contrast": contrast(event, timer, "online"),
        "replayed": len(r["trials"]),
        "prior_held": sum(v["held"] for v in r["trials"].values()),
        "negative_control": r["mask"]["event"],
        "files": {},
    }
    setup = read(ROOT / "examples/axle-camera.json")
    require(setup["camera"] == calibration(), "bad camera example")
    for name in ("timer", "nominal"):
        path = directory / (name + "-SIM.mp4")
        require(
            sha(path) == r["clips"][name] and MARK.encode() in path.read_bytes()[:65536], "incorrect movie"
        )
        original = r["fixed_preview"] if name == "timer" else r["trials"]["nominal"]
        replay = read_clip(path, setup)
        require(replay["event"] == original["event"], "lossy video changed the brake latch")
        error = max(abs(a - b) * 5 for a, b in zip(replay["x_5mm"], original["x"], strict=True))
        require(error <= 5, "drift in MP4 replay")
        result["files"][name] = {
            "worst_mm": error,
            "event": replay["event"],
            "brake_fired_s": max(original["brakes"].values()),
            "lost_s": original["window"]["first_support_violation_s"],
            "held": original["held"],
        }
    return result


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--out", type=Path, default=ROOT / "out/repair-study/streaming.json")
    args = a.parse_args()
    result = audit()
    save(args.out, result)
    print("RGB_DIGEST", digest(result), result)
