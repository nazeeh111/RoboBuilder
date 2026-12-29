"""Supply wheel tangent calculations with sections of the stock part primitives."""

from __future__ import annotations

import math
import tempfile
from pathlib import Path

from forge.io import require
from forge.repair.solids import dimensions
from forge.repair.wheels import AXLES, WHEELS, draft
from robobuilder.core.design import Design, compute_stats, place


def sections():
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        for frame in AXLES:
            for size in WHEELS:
                k = f"{frame}-{size}"
                _, p = draft(k + "-0", Path(tmp) / k)
                d = Design.load(str(p))
                s = compute_stats(d, place(d))
                solids = dimensions(p)
                lo, hi = s["axle_x_mm"]
                x, _, z = s["com_mm"]
                r = s["wheel_radius_mm"]
                span = hi - lo
                samples = []
                for u in range(-20, round(span) + 21):
                    h, name = min((body.clearance(lo + u - x), body.name) for body in solids)
                    if math.isfinite(h):
                        samples.append([u, round(h + z - r - s["ground_z_mm"], 4), name])
                require(len(samples) > 100 and span == 104, "unknown section")
                result[k] = {"radius": r, "span": span, "rear_distance": round(x - lo, 4), "points": samples}
    return result
