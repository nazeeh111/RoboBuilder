"""Generic side elevations. Only the drawing is public. No solver outcome or operating conditions."""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise

from forge.io import require

SHAPES = {"seam": (7, 18), "bridge": (40, 100), "trough": (25, 80)}


def number(n):
    return type(n) in (int, float) and math.isfinite(n)


@dataclass(frozen=True)
class Board:
    surface: str
    landing_mm: float
    points: tuple
    bumps: tuple = ()

    def __post_init__(self):
        require(self.surface in (*SHAPES, "custom"), "unknown drawing")
        require(number(self.landing_mm) and 240 <= self.landing_mm <= 352, "landing must be 240–352 mm")
        require(2 <= len(self.points) <= 40 and len(self.bumps) <= 20, "unsupported number of segments")
        require(
            all(len(pt) == 2 and all(number(n) for n in pt) for pt in (*self.points, *self.bumps)),
            "use pairs of coordinates",
        )
        require(
            self.points[0] == (0, 0) and 150 <= self.crest[0] <= 750,
            "start at [0,0] and finish 150–750 mm from the datum",
        )
        require(
            all(
                1 <= b - a and abs(h - z) <= 1.2 * (b - a) and -100 <= h <= 240
                for (a, z), (b, h) in pairwise(self.points)
            ),
            "check the scale, slope and order of the drawing",
        )
        require(
            all(0 < x < self.crest[0] and 0 < r <= 25 for x, r in self.bumps),
            "radii must be positive and at most 25 mm",
        )

    @property
    def crest(self):
        return self.points[-1]

    @property
    def goal(self):
        return self.crest[0] + 10

    @property
    def edge(self):
        return self.crest[0] + self.landing_mm

    @property
    def ridges(self):
        return self.bumps

    def paths(self):
        return list(pairwise(((-500, 0), *self.points, (self.edge, self.crest[1]))))


def parse(data):
    require(
        set(data) in ({"surface", "landing_mm", "dimension"}, {"surface", "landing_mm", "points", "bumps"}),
        "check the drawing fields",
    )
    if "points" in data:
        require(data["surface"] == "custom", "use custom for your own side profile")
        require(
            all(
                isinstance(pts, (list, tuple)) and all(isinstance(row, (list, tuple)) for row in pts)
                for pts in (data["points"], data["bumps"])
            ),
            "use a sequence of [x,z] and [x,radius] pairs",
        )
        return Board(
            "custom",
            data["landing_mm"],
            tuple(tuple(pt) for pt in data["points"]),
            tuple(tuple(pt) for pt in data["bumps"]),
        )
    name, h = data["surface"], data["dimension"]
    require(
        name in SHAPES and number(h) and SHAPES[name][0] <= h <= SHAPES[name][1],
        "profile dimension out of range",
    )
    nodes = {
        "seam": ((0, 0), (455, 0)),
        "bridge": ((0, 0), (105, h), (220, h), (360, 0), (435, 0)),
        "trough": ((0, 0), (115, -h), (215, -h), (405, 22), (455, 22)),
    }
    ridges = ((120, 0.4 * h), (250, h), (375, 0.6 * h)) if name == "seam" else ()
    return Board(name, data["landing_mm"], nodes[name], ridges)


def elevation(board):
    if board.surface == "custom":
        return {
            "surface": "custom",
            "landing_mm": board.landing_mm,
            "points": [list(p) for p in board.points],
            "bumps": [list(p) for p in board.bumps],
        }
    h = board.bumps[1][1] if board.surface == "seam" else abs(board.points[1][1])
    return {"surface": board.surface, "dimension": h, "landing_mm": board.landing_mm}


def action(first, obs, board, menu, shapes, mode="clearance"):
    from forge.repair.geometry import choose
    from forge.repair.policy import stopped

    if not obs.x or obs.flags:
        return stopped("Recover a continuous side view from GO.")
    return choose(first, obs, board, menu, shapes, mode)
