"""Offline controller replay. Input is an angle recording, output goes only to stdout."""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path


def commands(drive, goal, observed, low, high, speed):
    """At time i we know readings through i and can prepare setpoint i+1."""
    raw = drive["setpoint_rad"]
    rate = drive.get("trim_per_s", 0.0)
    h = drive["step_s"]
    if len(raw) != len(observed) or len(goal) != len(raw) or h != 0.01:
        raise ValueError("expected matching 100 Hz traces")
    sent = [raw[0]]
    for i, angle in enumerate(observed[:-1]):
        correction = (sent[i] - raw[i]) * (1 - 0.32 * h) + rate * h * (goal[i] - angle)
        command = raw[i + 1] + max(-math.pi / 12, min(math.pi / 12, correction))
        sent.append(min(high, sent[i] + speed * h, max(low, sent[i] - speed * h, command)))
    return sent


def main():
    folder = Path(__file__).resolve().parent
    drive = json.loads((folder / "Motor.json").read_text())
    task = json.loads((folder / "Task.json").read_text())
    input_path = Path(sys.argv[1]) if len(sys.argv) > 1 else folder / "Predicted.csv"
    with input_path.open() as f:
        rows = list(csv.DictReader(f))
    measured = [math.radians(float(r["angle_deg"])) for r in rows]
    if not all(
        math.isfinite(x) and abs(x) <= math.pi and abs(float(r["t_s"]) - i * 0.01) < 1e-6
        for i, (x, r) in enumerate(zip(measured, rows, strict=True))
    ):
        raise ValueError("expected a finite t_s,angle_deg trace starting at zero")
    with (folder / "Predicted.csv").open() as f:
        expected = list(csv.DictReader(f))
    goal = [math.radians(float(r["goal_deg"])) for r in expected]
    servo = task["servo"]
    output = commands(
        drive, goal, measured, *map(math.radians, servo["command_deg"]), math.radians(servo["slew_deg_s"])
    )
    if len(sys.argv) == 1 and any(
        abs(math.degrees(x) - float(r["issued_deg"])) > 1e-6
        for x, r in zip(output, expected, strict=True)
    ):
        raise ValueError("dry reference mismatch")
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(["t_s", "dry_command_deg"])
    for i, x in enumerate(output):
        w.writerow([f"{i * 0.01:.2f}", f"{math.degrees(x):.9f}"])


if __name__ == "__main__":
    main()
