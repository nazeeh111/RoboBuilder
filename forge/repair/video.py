"""Fixed side camera. Only a marker track, sampled at 8 Hz, reaches a decision."""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise

from forge.io import require

FPS = 8
SIZE = (320, 180)

CALIBRATION = {"go_s": 0, "pixels_per_m": 200, "origin_fraction": 60 / 320, "direction": "right"}
HORIZON = 6 * FPS + 1


@dataclass(frozen=True)
class Observation:
    """Calibrated horizontal coordinates in 5 mm units. No ID, label or file path."""

    x: tuple[int, ...]
    flags: tuple[str, ...] = ()

    def __post_init__(self):
        require(
            type(self.x) is tuple and len(self.x) <= HORIZON and all(type(x) is int for x in self.x),
            "malformed observation",
        )
        require(
            isinstance(self.flags, tuple) and all(isinstance(k, str) for k in self.flags), "invalid flags"
        )

    @property
    def crossing_frame(self):
        return next((i for i, x in enumerate(self.x) if x >= 40), None)


def sample(points, calibration):
    require(
        set(calibration) == set(CALIBRATION),
        "camera requires GO, scale, motion direction and obstacle origin",
    )
    go, scale, origin = (calibration[k] for k in ("go_s", "pixels_per_m", "origin_fraction"))
    require(
        all(type(v) in (int, float) and math.isfinite(v) for v in (go, scale, origin))
        and 0 <= go < 60
        and 100 <= scale <= 400
        and 0 < origin < 1
        and calibration["direction"] in ("left", "right"),
        "invalid side-camera calibration",
    )
    i = round(go * FPS)
    segment = points[i : i + HORIZON]
    if len(segment) < 10 or any(p is None for p in segment):
        return Observation(
            (),
            (
                "Missing or ambiguous marker. Record the same unpowered setup for calibration, then recover one uninterrupted side view from GO.",
            ),
        )
    sign = 1 if calibration["direction"] == "right" else -1
    xs = tuple(round(sign * (p[0] - SIZE[0] * origin) * 200 / scale) for p in segment)
    if any(abs(b - a) > 20 for a, b in pairwise(xs)):
        return Observation(
            (),
            ("Marker jumped more than 100 mm between frames. Check the scale and remove other red objects.",),
        )
    return Observation(xs)


def decode(clip, calibration):
    from forge.tracker import red_track

    return sample(red_track(clip), calibration)


def summarize(observation, drawing, robot):
    xs = observation.x
    require(bool(xs) and not observation.flags, "unusable camera observation")
    target = (drawing.goal + robot["back"] * 1000) / 5
    peak = max(xs)
    peak_frame = xs.index(peak)
    cue = "long" if peak > target + 10 else "short" if peak > target - 24 else "blocked"
    return {
        "approach_frame": observation.crossing_frame,
        "peak_frame": peak_frame,
        "peak_mm": peak * 5,
        "last_mm": xs[-1] * 5,
        "rollback_mm": (peak - xs[-1]) * 5,
        "cue": cue,
        "horizon_s": (len(xs) - 1) / FPS,
        "target_mm": round(target * 5, 3),
        "end_mm": round(drawing.edge - robot["front"] * 1000, 3),
    }
