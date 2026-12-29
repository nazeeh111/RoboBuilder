"""Public drawings in millimetres. No latent operating parameters."""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise

from forge.io import require

LINES = {
    "terrace": ((0, 0), (170, 78), (240, 78), (420, 170)),
    "hollow": ((0, 0), (130, -55), (235, -55), (460, 0)),
    "ribs": ((0, 0), (440, 0)),
    "ramp": ((0, 4.16), (395.896, 234.285)),
}
RIBS = ((95, 7), (230, 11), (345, 8))
NEW = ("terrace", "hollow", "ribs")


@dataclass(frozen=True)
class Drawing:
    surface: str
    landing_mm: float

    def __post_init__(self):
        require(
            self.surface in LINES
            and type(self.landing_mm) in (int, float)
            and math.isfinite(self.landing_mm)
            and 240 <= self.landing_mm <= 352,
            "choose a known profile and a 240 to 352 mm landing",
        )

    @property
    def crest(self):
        return (406.151, 233.6) if self.surface == "ramp" else LINES[self.surface][-1]

    @property
    def goal(self):
        return self.crest[0] + 10

    @property
    def edge(self):
        return self.crest[0] + self.landing_mm

    @property
    def ridges(self):
        return RIBS if self.surface == "ribs" else ()

    def paths(self):
        x, z = self.crest
        pts = LINES[self.surface]
        return [((-500, 0), (0, 0)), *pairwise(pts), ((x, z), (self.edge, z))]

    def native(self, gap, *, extended=False):
        """Uncertain stopping forecasts use a longer numerical runout to measure the peak."""
        end = 1100 if extended else self.edge
        surface = [
            gap * 0.001,
            self.goal * 0.001,
            self.crest[1] * 0.001,
            -0.13,
            10.0,
            end * 0.001,
            0.0,
            0.0,
            0.0,
            0.0,
        ]
        parts = []
        for i, ((x0, z0), (x1, z1)) in enumerate(self.paths()):
            if x0 == self.crest[0]:
                x1 = end
            parts.append([x0 * 0.001, z0 * 0.001, x1 * 0.001, z1 * 0.001, 0.0, 0.90 if z0 != z1 else 1.0, 0])
        for x, r in self.ridges:
            parts.append([x * 0.001, 0.0, x * 0.001, 0.0, r * 0.001, 0.90, 0])
        return surface, parts
