"""Show flexible chains as evenly spaced guides on the upstream pitch line.

These are schematic link envelopes, not printable meshes or a chain dynamics model.
"""

from __future__ import annotations

import math
import numpy as np
from robobuilder.core.mechanisms import chain_geoms, CHAIN_HALF_T, CHAIN_HALF_W

from .io import require


def hinges(geometry):
    """Lay out a chain along two straight external tangents and two circular wraps."""
    g = geometry
    e = (g.cb - g.ca) / g.D
    n = np.cross(g.axis, e)
    alpha = math.acos((g.ra - g.rb) / g.D)
    run = math.sqrt(g.D**2 - (g.ra - g.rb) ** 2)
    arc_b = 2 * g.rb * alpha
    arc_a = 2 * g.ra * (math.pi - alpha)
    length = 2 * run + arc_b + arc_a
    require(abs(length - g.loop_mm) < 0.0001, "chain length mismatch")

    def radius(t):
        return e * math.cos(t) + n * math.sin(t)

    high = g.ca + g.ra * radius(alpha)
    low = g.cb + g.rb * radius(-alpha)
    tangent = (g.cb + g.rb * radius(alpha) - high) / run
    returning = (g.ca + g.ra * radius(-alpha) - low) / run

    def point(s):
        if s < run:
            return high + tangent * s
        s -= run
        if s < arc_b:
            return g.cb + g.rb * radius(alpha - s / g.rb)
        s -= arc_b
        if s < run:
            return low + returning * s
        return g.ca + g.ra * radius(-alpha - (s - run) / g.ra)

    return np.array([point(i * length / g.chain.links) for i in range(g.chain.links)])


def diagram(design, placed):
    from .viewer_export import encoded

    routes = []
    for g in chain_geoms(design, placed):
        require(not isinstance(g, list) and not g.errors, "unresolved chain")
        points = hinges(g)
        start = g.chain.gears[0]
        body = []
        colors = []
        indices = []

        # Two rails and a transverse pin per link. Gaps indicate the joints.
        def box(center, along, normal, axis, light):
            base = len(body)
            for x, y, z in (
                (-1, -1, -1),
                (1, -1, -1),
                (1, 1, -1),
                (-1, 1, -1),
                (-1, -1, 1),
                (1, -1, 1),
                (1, 1, 1),
                (-1, 1, 1),
            ):
                body.append(center + x * along + y * normal + z * axis)
                colors.append(light)
            for a, b, c, d in (
                (0, 3, 2, 1),
                (4, 5, 6, 7),
                (1, 2, 6, 5),
                (0, 4, 7, 3),
                (3, 7, 6, 2),
                (0, 1, 5, 4),
            ):
                indices.extend([base + a, base + b, base + c, base + a, base + c, base + d])

        for i, (a, b) in enumerate(zip(points, np.roll(points, -1, axis=0), strict=True)):
            step = b - a
            t = step / np.linalg.norm(step)
            norm = np.cross(g.axis, t)
            for sign in (-1, 1):
                center = (a + b) * 0.5 + g.axis * sign * (CHAIN_HALF_W - 0.7)
                box(
                    center,
                    step * 0.46,
                    norm * CHAIN_HALF_T,
                    g.axis * 0.6,
                    (68, 81, 87) if i % 2 else (103, 119, 128),
                )
            box(a, t * 0.68, norm * 0.68, g.axis * CHAIN_HALF_W, (164, 175, 178))
        origin = placed[start].p
        xyz = np.rint(100 * (np.asarray(body) - origin))
        require(np.abs(xyz).max() <= 32767 and len(body) < 65536, "route too large")
        routes.append(
            {
                "name": g.chain.name,
                "gears": list(g.chain.gears),
                "links": g.chain.links,
                "length_mm": round(g.loop_mm, 3),
                "slack_mm": round(g.slack_mm, 3),
                "xyz": origin.tolist(),
                "geometry": {
                    "vertices": encoded(xyz.astype("<i2").tobytes()),
                    "triangles": encoded(np.asarray(indices, dtype="<u2").tobytes()),
                    "colors": encoded(np.asarray(colors, dtype="u1").tobytes()),
                },
            }
        )
    return routes
