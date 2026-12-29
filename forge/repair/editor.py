"""Synthesize one bounded timing change. No alternate outcomes or sensor values."""

from __future__ import annotations

import itertools
import math
from statistics import median

from forge.io import require
from forge.repair.video import FPS, HORIZON, summarize

EDITORS = ("fixed_time", "retime")


def stretch(program, end):
    require(type(end) in (int, float) and math.isfinite(end) and 0.11 < end <= 60, "invalid end time")
    base = program[-1]["t"]
    require(
        program[0]["t"] == 0
        and program[-1]["level"] == "brake"
        and abs(end - base) <= min(1.20, 0.35 * base) + 1e-9,
        "outside timing envelope",
    )
    patched = [
        {"t": round(t["t"] * end / base, 3), "motor": t["motor"], "level": t["level"]} for t in program
    ]
    require(
        all(b["t"] - a["t"] >= 0.10 for a, b in itertools.pairwise(patched)),
        "compressed event overlap",
    )
    return patched


def edit(first, obs, draw, mode):
    require(mode in EDITORS, "unsupported edit")

    def stop(why):
        return {"action": "stop", "why": why, "end_ms": None}

    if obs.flags or len(obs.x) < 10:
        return stop("No continuous approach. Recover a calibrated clip from GO.")
    x = [5 * v for v in obs.x]
    m = first["model"]
    s = summarize(obs, draw, m)
    if abs(x[0] + first["gap"] + 1000 * m["front"]) > 24:
        return stop("Check the position of the marker and the GO time.")
    if len(x) < HORIZON and max(x) < s["end_mm"] - 12 and s["cue"] != "long":
        return stop("The recording stops too early to estimate braking.")
    if max(x) - x[0] < 20:
        return stop("Too little recorded movement to infer a correction.")
    t = first["brake"]
    margin = s["end_mm"] - s["target_mm"]
    aim = s["target_mm"] + 0.40 * margin
    details = {"aim_mm": round(aim, 3)}
    if mode == "fixed_time":
        target = t + (-0.30 if s["cue"] == "long" else 0.30)
    elif max(x) >= aim:
        i = next(i for i, v in enumerate(x) if v >= aim)
        require(i > 0 and x[i] > x[i - 1], "invalid approach")
        crossing = (i - 1 + (aim - x[i - 1]) / (x[i] - x[i - 1])) / FPS
        target = crossing - 0.12
        details["crossing_s"] = round(crossing, 4)
    else:
        end = min(math.floor(t * FPS), len(x) - 1)
        # Three windows reduce sensitivity to one uncertain camera frame.
        rates = [(x[end] - x[end - j]) * FPS / j for j in (4, 6, 8)]
        late = median(rates)
        average = (max(x) - x[0]) / t
        if late < 45 or average < 70:
            return stop(
                "The marker already stopped before the brake. A longer command has no reliable speed estimate."
            )
        velocity = 0.60 * late + 0.40 * average
        target = t + (aim - max(x)) / velocity
        details.update(speed_mm_s=round(velocity, 3), remaining_mm=round(aim - max(x), 3))
    limit = min(1.2, 0.35 * t)
    low = math.ceil((t - limit) * 20 - 1e-8)
    high = math.floor((t + limit) * 20 + 1e-8)
    when = max(low, min(high, math.floor(target * 20 + 0.5 + 1e-9))) * 50
    if abs(when - 1000 * t) < 25:
        return stop("The estimated correction is below the timing resolution.")
    return {"action": "patch", "end_ms": when, "program": stretch(first["program"], when / 1000), **details}
