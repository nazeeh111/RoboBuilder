"""Dry logic with no simulator imports. All times from GO and all positions relative to the ramp foot."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class Landmark:
    span_mm: int
    crest_mm: float
    last: int | None = None
    count: int = 0
    choice: dict | None = None

    def __post_init__(self):
        if type(self.span_mm) is not int or self.span_mm not in (96, 104, 112):
            raise ValueError("measure the axle span of a supported large-wheel layout")
        if type(self.crest_mm) not in (int, float) or not 375 <= self.crest_mm <= 440:
            raise ValueError("measure the horizontal distance from the panel foot to the landing")

    @property
    def threshold(self):
        # Integer 5 mm bins. Choose the nearest bin, including the original 470 mm for the stock d2 course.
        return math.floor((self.crest_mm + self.span_mm / 2 + 16) / 5 + 0.5)

    def push(self, x):
        """Pass just one 8 Hz axle midpoint tick. A decision is irreversible."""
        if self.choice is not None:
            return self.choice
        k = self.count
        self.count += 1
        if (
            type(x) is not int
            or (self.last is not None and abs(x - self.last) > 20)
            or (self.last is None and abs(5 * x + 25 + 31.32 + self.span_mm / 2) > 25)
        ):
            self.choice = {"reason": "invalid marker", "frame": k, "brake_ms": None}
        elif x >= self.threshold:
            ms = max(2850, min(4050, ((125 * (k + 1) + 49) // 50) * 50))
            self.choice = {"reason": "crossing", "frame": k, "brake_ms": ms}
        elif k >= 31:
            self.choice = {"reason": "timeout", "frame": k, "brake_ms": 4050}
        self.last = x
        return self.choice


def decide(span_mm, crest_mm, track):
    client = Landmark(span_mm, crest_mm)
    for v in track:
        action = client.push(v)
        if action is not None:
            return action
    return {"reason": "incomplete", "frame": client.count - 1, "brake_ms": None}


def fixed_from_clip(event):
    """Use the same landmark from the FIRST film. No response to the retry."""
    if event["reason"] == "crossing":
        return event["brake_ms"]
    if event["reason"] == "timeout":
        return 3350
    return None
