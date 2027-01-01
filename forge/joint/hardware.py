"""Continuous geometry checks and a stock-constrained spring layout generator."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from math import ceil

import numpy as np

from forge.io import require

from .task import HUB, Eye

# Measurements in millimetres. A separate plane carries each spring. These are
# interface assumptions, not material ratings or collision checks on an unknown host.
EYE_CLEAR = 9.0
SPRING_RADIUS = 4.0
TOLERANCE = 1.5
PITCH_Z = 14
BASE_OFFSET = 16


def _dot_extreme(angles, near, lo, hi):
    """Largest cosine on a closed arc. No assumption that it stays in one quadrant."""
    target = angles if near else angles + np.pi
    a = target + np.ceil((lo - target) / (2 * np.pi)) * (2 * np.pi)
    best = np.maximum(np.cos(target - lo), np.cos(target - hi))
    return np.where(a <= hi, 1.0, best)


def margins(rig, x, y, r, k, free, travel, force):
    """Bound every span, force and clearance, including between trajectory samples."""
    lo, hi = rig.envelope
    # A = fixed eye. B = pickup radius r at angular position q from down.
    a = np.hypot(x, y)
    phi = np.arctan2(x, -y)
    near = _dot_extreme(phi, True, lo, hi)
    far = -_dot_extreme(phi, False, lo, hi)
    shortest = np.sqrt(np.maximum(0.0, a * a + r * r - 2 * a * r * near))
    longest = np.sqrt(np.maximum(0.0, a * a + r * r - 2 * a * r * far))
    # Minimum distance from the axle to AB is monotone in cos(q-phi)
    # until the perpendicular leaves the segment. Then the nearer eye limits it.
    h = a * r * np.sqrt(np.maximum(0.0, 1 - far**2)) / np.maximum(longest, 1e-8)
    gap = np.where(a * r * far < np.minimum(a * a, r * r), h, np.minimum(a, r))
    proj = np.clip(a * near, 0, rig.link.bar * 1000)
    fixed = np.sqrt(np.maximum(0.0, a * a + proj * proj - 2 * a * proj * near))
    radius = rig.link.reach * 1000
    tip = np.sqrt(np.maximum(0.0, a * a + radius**2 - 2 * a * radius * near))
    end = np.where(rig.link.mass > 0.0, np.minimum(tip, np.abs(radius - r)) - 23.0, np.inf)
    peak = k * (longest + TOLERANCE - free) * 0.001
    return {
        "tension_mm": shortest - free - TOLERANCE,
        "extension_margin_mm": free + travel - longest - TOLERANCE,
        "force_margin_N": force - peak,
        "post_hub_mm": a - HUB - EYE_CLEAR / 2 - TOLERANCE,
        "hub_margin_mm": gap - HUB - SPRING_RADIUS - TOLERANCE,
        "post_margin_mm": fixed - 13.0 - TOLERANCE,
        "payload_margin_mm": end - TOLERANCE,
        "edge_mm": np.minimum(rig.width / 2 - np.abs(x), rig.height / 2 - np.abs(y)) - 8.0,
        "corner_mm": np.hypot(rig.width / 2 - 10 - np.abs(x), rig.height / 2 - 10 - np.abs(y)) - 10.0,
        "pickup_margin_mm": np.minimum(r - rig.pickups[0], rig.pickups[1] - r),
    }


def pair_clearance(layouts, lo, hi):
    """Bound the swept distance from both outer posts to the inner spring.

    The relative point-to-segment speed is bounded by the sum of moving
    eye radii. Subtract the travel over half the uniform sample spacing.
    """
    x, y, r, u, v, w = np.array([[a.x, a.y, a.radius, b.x, b.y, b.radius] for a, b in layouts], float).T[
        :, :, None
    ]
    n = 1 + ceil((hi - lo) * np.max(r + w) / 4)
    q = np.linspace(lo, hi, n)
    sn, cs = np.sin(q), -np.cos(q)
    dx, dy = sn * r - x, cs * r - y

    def gap(px, py):
        fraction = np.clip(((px - x) * dx + (py - y) * dy) / np.maximum(1e-12, dx * dx + dy * dy), 0.0, 1.0)
        return np.min(np.hypot(x + fraction * dx - px, y + fraction * dy - py), axis=1)

    return np.minimum(gap(u, v), gap(sn * w, cs * w)) - EYE_CLEAR - TOLERANCE - 2.0


def paired_gap(first, second, lo, hi):
    return float(pair_clearance([(first, second)], lo, hi)[0])


def inspect(rig, eyes):
    """Return a checkable bill for the proposed change, or reject the proposal."""
    require(len(eyes) <= rig.kits and len(eyes) <= 2, "not enough mounting kits")
    require(
        all(type(e.raised) is bool for e in eyes)
        and sum(e.raised for e in eyes) <= 1
        and (len(eyes) < 2 or not eyes[0].raised),
        "only one bridge on the outside",
    )
    require(rig.price(eyes) <= rig.max_cost + 1e-9, "over hardware budget")
    if not eyes:
        return []
    require(rig.depth_mm >= BASE_OFFSET + (len(eyes) - 1) * PITCH_Z + 7, "insufficient side clearance")
    used = Counter(e.code for e in eyes)
    require(all(k in rig.stock and n <= rig.stock[k].count for k, n in used.items()), "missing stock")
    details = []
    for j, e in enumerate(eyes):
        require(all(type(a) is int and a % rig.grid == 0 for a in (e.x, e.y, e.radius)), "off drilling grid")
        s = rig.stock[e.code]
        d = margins(rig, e.x, e.y, e.radius, s.k, s.free, s.travel, s.rated)
        if e.raised:
            require(
                rig.cap_height is not None and rig.depth_mm >= BASE_OFFSET + PITCH_Z + 7,
                "bridge not supplied or no headroom",
            )
            d["hub_margin_mm"] = BASE_OFFSET + PITCH_Z - rig.cap_height - SPRING_RADIUS - TOLERANCE
        if j:
            d["other_spring_mm"] = paired_gap(eyes[0], e, *rig.envelope)
        require(min(d.values()) >= -1e-8, "layout fails " + min(d, key=d.get))
        details.append(
            {
                "placement": e._asdict(),
                "spring": asdict(s),
                "plane_mm": BASE_OFFSET + PITCH_Z * max(j, int(e.raised)),
                "moving_mass_g": rig.eye_kg(e) * 1000,
                "margins": {k: float(v) for k, v in d.items() if np.isfinite(v)},
            }
        )
    return details


def search_space(rig, rng, n=8192):
    """Draw positions in physical coordinates. The generator has no catalogue of repairs."""
    live = [s for s in rig.stock.values() if s.count and s.cost + rig.mount_cost <= rig.max_cost + 1e-9]
    if not live or rig.kits == 0 or rig.depth_mm < BASE_OFFSET + 7:
        return []
    g = rig.grid
    i, j = (ceil(rig.pickups[0] / g), rig.pickups[1] // g)
    if i > j:
        return []
    rx = rig.width // (2 * g)
    ry = rig.height // (2 * g)
    x = rng.integers(-rx, rx + 1, n) * g
    y = rng.integers(-ry, ry + 1, n) * g
    r = rng.integers(i, j + 1, n) * g
    which = rng.integers(0, len(live), n)
    k, f, t, u = np.array([[s.k, s.free, s.travel, s.rated] for s in live])[which].T
    relax = (
        rig.cap_height is not None
        and rig.depth_mm >= BASE_OFFSET + PITCH_Z + 7
        and BASE_OFFSET + PITCH_Z - rig.cap_height >= SPRING_RADIUS + TOLERANCE
    )
    checks = margins(rig, x, y, r, k, f, t, u)
    up = checks["hub_margin_mm"] < 0.0
    if relax:
        del checks["hub_margin_mm"]
    valid = np.minimum.reduce(list(checks.values())) >= 0.0
    rods = [
        Eye(live[which[i]].code, int(x[i]), int(y[i]), int(r[i]), bool(up[i]))
        for i in np.flatnonzero(valid)
        if not up[i] or live[which[i]].cost + rig.extra_cost + rig.mount_cost <= rig.max_cost
    ]
    return list(dict.fromkeys(rods))


def pairs(rig, bank, rng, *, budget=384):
    if rig.kits < 2 or rig.depth_mm < BASE_OFFSET + PITCH_Z + 7 or len(bank) < 2:
        return []
    keep = []
    for i, j in rng.integers(0, len(bank), (budget, 2)):
        a, b = bank[i], bank[j]
        if a.raised and b.raised:
            continue
        if a.raised:
            a, b = b, a
        if a == b or rig.price((a, b)) > rig.max_cost or a.code == b.code and rig.stock[a.code].count < 2:
            continue
        keep.append((a, b))
    if keep:
        mask = pair_clearance(keep, *rig.envelope) >= 0.0
        keep = [k for k, ok in zip(keep, mask, strict=True) if ok]

    return list(dict.fromkeys(keep))
