"""Motion and ground-clearance reasoning for reversible wheel repairs.

The ground-contact calculation is a two-wheel, quasi-static screen.
It uses the public drawing and the lower sections of the placed parts.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise
from statistics import median

from forge.io import require
from forge.repair.policy import duration, stopped
from forge.repair.video import HORIZON, summarize

FAMILIES = {"crown": (32, 70), "sill": (9, 20), "bench": (36, 84)}
RULES = ("direct", "timing", "wheels", "clearance")


@dataclass(frozen=True)
class Profile:
    surface: str
    dimension: float
    landing_mm: float

    def __post_init__(self):
        require(self.surface in FAMILIES, "unknown elevation drawing")
        lo, hi = FAMILIES[self.surface]
        require(lo <= self.dimension <= hi and 240 <= self.landing_mm <= 352, "invalid drawing dimensions")

    @property
    def nodes(self):
        h = self.dimension
        return {
            "crown": ((0, 0), (180, h), (360, 0), (445, 0)),
            "sill": ((0, 0), (470, 0)),
            "bench": ((0, 0), (225, h), (300, h), (465, h + 25)),
        }[self.surface]

    @property
    def ridges(self):
        return ((185, self.dimension), (365, 5)) if self.surface == "sill" else ()

    @property
    def crest(self):
        return self.nodes[-1]

    @property
    def goal(self):
        return self.crest[0] + 10

    @property
    def edge(self):
        return self.crest[0] + self.landing_mm

    def paths(self):
        pts = ((-500, 0), *self.nodes, (self.edge, self.crest[1]))
        return list(pairwise(pts))


def tangent(draw, x, r):
    """Highest non-intersecting wheel centre coordinate with a vertical axle load."""
    heights = []
    for (a, z), (b, w) in draw.paths():
        if x < a - r or x > b + r:
            continue
        m = (w - z) / (b - a)
        touch = min(b, max(a, x + r * m / math.sqrt(1 + m * m)))
        heights.append(z + m * (touch - a) + math.sqrt(max(0, r * r - (x - touch) ** 2)))
    for center, radius in draw.ridges:
        if abs(x - center) <= r + radius:
            heights.append(math.sqrt(max(0, (r + radius) ** 2 - (x - center) ** 2)))
    return max(heights, default=-200.0)


def axle_pose(draw, rear_x, radius, base):
    z = tangent(draw, rear_x, radius)
    theta = 0.0
    for _ in range(10):
        f = rear_x + base * math.cos(theta)
        height = tangent(draw, f, radius)
        angle = math.asin(max(-1.0, min(1.0, (height - z) / base)))
        if abs(theta - angle) < 1e-6:
            break
        theta = angle
    return z, math.cos(theta), math.sin(theta)


@lru_cache(maxsize=256)
def _sweep(draw, outline):
    radius, span, rear_distance, points = outline
    worst = None
    for rear in range(-round(span) - 25, round(draw.crest[0]) + 1, 2):
        z, c, s = axle_pose(draw, rear, radius, span)
        for u, v, name in points:
            x = rear + c * u - s * v
            h = z + s * u + c * v
            gap = h - tangent(draw, x, 0)
            if worst is None or gap < worst[0]:
                worst = (gap, name, x, rear + c * rear_distance, h)
    require(worst is not None, "missing section")
    gap, part, x, center, h = worst
    return {
        "part": part,
        "station_mm": round(x, 2),
        "gap_mm": round(gap, 2),
        "center_mm": round(center, 2),
        "part_height_mm": round(h, 2),
    }


def sweep(drawing, section):
    return _sweep(
        drawing,
        (
            section["radius"],
            section["span"],
            section["rear_distance"],
            tuple(tuple(q) for q in section["points"]),
        ),
    )


def choose(key, obs, drawing, menu, sections, mode="clearance"):
    """One attempt, no access to an outcome table or other candidate video."""
    require(mode in RULES and key in menu, "unsupported input")
    first = menu[key]
    if obs.flags or len(obs.x) < 10:
        return stopped("Unreliable track. Recover the side view from GO.")
    start = first["model"]
    xs = [5 * x for x in obs.x]
    if abs(xs[0] + first["gap"] + 1000 * start["front"]) > 24:
        return stopped("Check the scale and GO marker position.")
    signal = summarize(obs, drawing, start)
    if len(xs) < HORIZON and signal["cue"] != "long":
        return stopped("Missing end of the video.")
    frame, size, _ = key.split("-")
    require(size == "small", "expected the original small-wheel assembly")
    stock = frame + "-small"
    large = frame + "-large"
    same = sorted((k for k, f in menu.items() if f["chassis"] == stock), key=lambda k: (duration(menu[k]), k))
    if mode == "direct":
        if len(same) < 2:
            return stopped("No alternative schedule in stock.")
        i = same.index(key)
        j = -1 if signal["cue"] == "long" else 1
        chosen = same[i + j] if 0 <= i + j < len(same) else same[i - j]
        return {"action": "patch", "chosen": chosen, "why": "One adjacent schedule.", "motion": signal}
    witness = sweep(drawing, sections[stock])
    replacement = sweep(drawing, sections[large])
    # Four frames, still under power. Compare a motion plateau with the
    # location of the predicted geometric interference, allowing for body pitch.
    powered = min(len(xs) - 1, math.floor(8 * (first["brake"] - 0.1)))
    locked = any(
        abs(xs[i] - xs[i - 4]) <= 15 and abs(xs[i] - witness["center_mm"]) <= 65
        for i in range(4, powered + 1)
    )
    proposal = mode == "wheels" or (mode == "clearance" and locked and witness["gap_mm"] < -0.5)
    info = {"motion": signal, "blocked_under_power": locked, "before": witness, "larger": replacement}
    if proposal and mode == "clearance" and replacement["gap_mm"] < 1.0:
        return stopped(
            "Neither wheel set clears the predicted contact with a 1 mm allowance. Hold construction.", **info
        )
    targets = [k for k, v in menu.items() if k != key and v["chassis"] == (large if proposal else stock)]
    if not targets:
        return stopped("No accepted edit is available for this wheel set.", **info)
    # Fit speed to the visible run-in. Use the observed travel per motor
    # second as well if the marker did not stall on the way to the landing.
    speed = median((xs[j] - xs[0]) * 8 / j for j in (3, 4, 5))
    if speed < 55:
        return stopped("Insufficient visible approach speed. Check scale and drive engagement.", **info)
    level = (first["program"][0]["level"] / 7) ** 0.87411069
    speed /= level
    if not locked:
        elapsed = min(duration(first), (len(xs) - 1) / 8 * level)
        rate = (max(xs) - xs[0]) / elapsed
        speed = 0.75 * rate + 0.25 * speed

    def score(candidate):
        v = menu[candidate]
        robot = v["model"]
        estimate = speed * robot["radius"] / start["radius"]
        left = drawing.goal + robot["back"] * 1000
        right = drawing.edge - robot["front"] * 1000
        wanted = (left + right) / 2 + robot["front"] * 1000 + v["gap"]
        actual = estimate * (duration(v) + 0.06)
        return abs(wanted - actual), candidate

    best = min(targets, key=score)
    return {
        "action": "rebuild" if proposal else "patch",
        "chosen": best,
        "why": "The powered stall coincides with a predicted clearance deficit. Exchange only the four wheels."
        if proposal and mode == "clearance"
        else "Select the closest supported travel on the chosen wheel set.",
        "run_in_mm_s": round(speed, 3),
        **info,
    }
