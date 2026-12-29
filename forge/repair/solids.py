"""Resolve the schematic belly into actual oriented part primitives, in millimetres."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from forge.io import require
from robobuilder.core.design import Design, compute_stats, place
from robobuilder.core.dfm import SHRINK, _part_obbs


@dataclass(frozen=True)
class Solid:
    name: str
    center: tuple
    radii: tuple
    cylinder: bool

    def distance(self, point):
        """Euclidean gap to the solid, including flat cylinder ends, with zero inside."""
        dx, dy, dz = [abs(a - b) for a, b in zip(point, self.center, strict=True)]
        w, d, h = self.radii
        if self.cylinder:
            return math.hypot(max(0, math.hypot(dx, dz) - w), max(0, dy - d))
        return math.hypot(max(0, dx - w), max(0, dy - d), max(0, dz - h))

    def clearance(self, x):
        dx = abs(x - self.center[0])
        w, _, h = self.radii
        if dx > w:
            return math.inf
        return self.center[2] - (math.sqrt(max(0, w * w - dx * dx)) if self.cylinder else h)


def dimensions(path: Path):
    d = Design.load(str(path))
    bodies = place(d)
    stats = compute_stats(d, bodies)
    center = np.array(stats["com_mm"])
    parts = []
    for name, b in bodies.items():
        if b.bp.kind == "wheel":
            continue
        boxes = _part_obbs(b)
        require(len(boxes) > 0, "missing part bounds")
        cylinder = hasattr(b.bp.shape, "half_len")
        for ctr, axes, half in boxes:
            # These particular stock builds have only axis-aligned primitives.
            require(np.allclose(axes, np.rint(axes), atol=1e-6), "unsupported oblique part")
            radii = np.abs(axes) @ (half + SHRINK)
            if cylinder:
                axis = b.bp.shape.axis
                require(
                    abs(axes[1, "xyz".index(axis)]) > 0.999 and abs(radii[0] - radii[2]) < 1e-6,
                    "unknown bearing orientation",
                )
            parts.append(
                Solid(name, tuple(float(v) for v in ctr - center), tuple(float(v) for v in radii), cylinder)
            )
    require(len({s.name for s in parts}) == len(bodies) - 4, "missing collisions")
    return parts


def profile(parts, height_mm):
    lowest, key = min((s.center[2] - s.radii[2] + height_mm, s.name) for s in parts)
    middle, feature = min((s.clearance(0) + height_mm, s.name) for s in parts)
    return {
        "lowest_mm": round(lowest, 4),
        "lowest_part": key,
        "center_mm": round(middle, 4),
        "center_part": feature,
    }
