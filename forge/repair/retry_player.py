"""Offline preview from a first film and, if requested, a second camera. No device driver."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

if __package__:
    from .landmark import Landmark
    from .window import choose, live_time
else:
    from landmark import Landmark
    from window import choose, live_time

ROOT = Path(__file__).resolve().parent


def detect(span, crest, samples):
    gate = Landmark(span, crest)
    for value in samples:
        note = gate.push(value)
        if note:
            return note
    return {"brake_ms": None, "frame": gate.count - 1, "reason": "incomplete"}


def decide(profile, crest, first, retry=None):
    """No case identifiers, outcome fields, trajectory files or simulator data."""
    span = profile["span_mm"]
    line = 5 * Landmark(span, crest).threshold
    event = detect(span, crest, first)
    initial = choose(event, profile["cutoff"], profile["slots_ms"])
    action = initial["mode"]
    t = initial["time_ms"]
    follow = None
    if action == "measure" and retry is not None:
        follow = detect(span, crest, retry)
        if follow["reason"] == "crossing":
            action = "event"
            t = live_time(follow, profile["slots_ms"])
        else:
            action = "stop"
    if action == "stop":
        why = "Keep power isolated. Recover one continuous, calibrated hub view from GO."
        if follow and follow["reason"] == "timeout":
            why = "The retry missed the line by the deadline. No proposal. Check drive, contact and scale separately."
    elif action == "measure":
        why = (
            "Keep all 31 pieces. The retry needs its own hub measurement."
            if event["reason"] == "crossing"
            else "The first film never reached the line in time. Keep all 31 pieces. The retry needs its own hub measurement."
        )
    elif action == "patch":
        why = "Keep all 31 pieces, 25 mm gap and level 6. Review the timer from the first film. No retry measurement used."
    else:
        why = "This command is tied to the measured retry. Never turn it into a preset."
    return {
        "action": action,
        "line_mm": line,
        "brake_ms": t,
        "first": {"frame": event["frame"], "reason": event["reason"]},
        "retry": {"frame": follow["frame"], "reason": follow["reason"]} if follow else None,
        "why": why,
        "dry_only": True,
        "physical_pass": None,
        "target_pass": None,
    }


def checked(meta, key):
    p = ROOT / key
    if (
        p.is_symlink()
        or not p.resolve().is_relative_to(ROOT)
        or hashlib.sha256(p.read_bytes()).hexdigest() != meta["files"].get(key)
    ):
        raise ValueError("Incorrect file " + key)
    return json.loads(p.read_text())


def rows(path):
    with path.open(encoding="utf-8") as f:
        for k, line in enumerate(f):
            row = json.loads(line)
            if (
                not isinstance(row, dict)
                or set(row) != {"frame", "x_5mm"}
                or type(row["frame"]) is not int
                or row["frame"] != k
            ):
                raise ValueError("Missing or invalid sample " + str(k))
            yield row["x_5mm"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--example", choices=("early", "measure", "lost"))
    source.add_argument("--first", type=Path, help="JSONL of hub positions from GO, 8 Hz")
    p.add_argument("--frame", choices=("G104", "E104", "T112"))
    p.add_argument("--crest-mm", type=float)
    p.add_argument("--show-retry", action="store_true", help="feed the requested simulated retry")
    p.add_argument("--retry-file", type=Path)
    p.add_argument("--watch", action="store_true", help="request live observation on every readable start")
    a = p.parse_args()
    meta = json.loads((ROOT / "manifest.json").read_text())
    if meta["dry_only"] is not True or meta["physical_pass"] is not None:
        raise ValueError("Unknown kit")
    profiles = checked(meta, "profiles.json")
    if a.example:
        if a.first or a.retry_file or a.frame or a.crest_mm is not None:
            p.error("choose a single input type")
        sample = checked(meta, "examples/" + a.example + ".json")
        frame = sample["frame"]
        crest = sample["crest_mm"]
        first = sample["x"]
        second = sample.get("retry") if a.show_retry else None
        if a.show_retry and second is None:
            p.error("no requested retry in this example")
    else:
        if a.show_retry or a.frame is None or a.crest_mm is None:
            p.error("supply --frame and --crest-mm with --first")
        if a.retry_file and (
            a.retry_file.resolve() == a.first.resolve() or a.retry_file.read_bytes() == a.first.read_bytes()
        ):
            p.error("two independent files required")
        frame = a.frame
        crest = a.crest_mm
        first = rows(a.first)
        second = rows(a.retry_file) if a.retry_file else None
    profile = profiles[frame]
    if a.watch:
        profile = {**profile, "cutoff": 0}
    result = decide(profile, crest, first, second)
    if second is not None and not result["retry"]:
        p.error("no second input was requested")
    print("Dry preview only. No device opened.")
    print(result["action"].upper(), frame, "· line", result["line_mm"], "mm")
    print(result["why"])
    if result["brake_ms"] is None:
        return
    folder = "frames/" + frame + "/" + str(result["brake_ms"]) + "/"
    design = checked(meta, folder + "design.json")
    ir = checked(meta, folder + "program.json")["ir"]
    proof = checked(meta, folder + "reference.json")
    time = result["brake_ms"] / 1000
    if (
        not proof["passed"]
        or proof["sha256"] != meta["files"][folder + "design.json"]
        or design["motor_program"]
        != [{"motor": "all", "level": 6, "t": 0}, {"motor": "all", "level": "brake", "t": time}]
        or design["start_gap_mm"] != 25
        or len(ir) != 2
        or ir[0]["A"] != "6"
        or ir[1]["A"] != "brake"
        or ir[-1]["t"] != time
    ):
        raise ValueError("Inconsistent schedule")
    if a.example == "early":
        print("STOP. This proposal failed on the simulated example. Dry comparison only.")
    if a.example == "measure":
        print("Held in this one simulated retry only. Do not reuse the observed time.")
    print("Brake shift", result["brake_ms"] - 3050, "ms")
    for v in ir:
        print(f"{v['t']:.2f} s   channel {v['ch']}   A {v['A']}   B {v['B']}")
    print("Only stock Ramp 1 crossing was qualified. Confirm stopping independently.")


if __name__ == "__main__":
    main()
