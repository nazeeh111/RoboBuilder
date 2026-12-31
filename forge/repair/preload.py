"""An unmarked 8 Hz brake that can only shorten a preloaded program. Standard library only."""

from __future__ import annotations

import math
from itertools import product

if __package__:
    from .beam import RADIUS, H, W, geometry
else:
    from beam import RADIUS, H, W, geometry

PRELOADED = 3050
ERROR_PX = 2
CANDIDATES = (2650, 2750, 2850, 2900, 3000, 3050)


def eligible(times):
    if (
        not isinstance(times, (tuple, list))
        or not times
        or any(type(t) is not int or t not in CANDIDATES for t in times)
        or sorted(set(times)) != list(times)
        or times[-1] != PRELOADED
    ):
        raise ValueError("expected an ordered, checked menu ending at 3050 ms")
    return tuple(times)


def choices(times, first):
    slots = eligible(times)
    direct = min(slots, key=lambda t: (abs(t - 2750), t)) if first["crossed"] else PRELOADED
    return {
        "repeat": PRELOADED,
        "early": slots[0],
        "direct": direct,
        "first": first["ms"],
        "live": "live",
        "guard": "guard",
    }


def cover(lo, hi):
    # Down and up padding includes both sides of an exact half-pixel boundary.
    return range(math.floor(lo + 0.5 - 1e-7), math.floor(hi + 0.5 + 1e-7) + 1)


def windows(cal, error):
    """A superset for every admissible perturbation. Nominal first. No grid interpolation."""
    view = geometry(cal)
    nominal = (*view["x"], view["y"][2], view["y"][3] - view["y"][2])
    if error == 0:
        return [nominal]
    if type(error) is not int or not 1 <= error <= 3:
        raise ValueError("expected one, two or three pixels")
    a, b = cal["a"], cal["b"]
    p = error
    if any(not (p <= x < W - p and p <= y < H - p) for x, y in (a, b)):
        raise ValueError("mark uncertainty reaches the border")
    s = (b[0] - a[0]) / 352
    low, high = abs(s) - 2 * p / 352, abs(s) + 2 * p / 352
    if low < 0.12 or high > 0.40:
        raise ValueError("calibration uncertainty exceeds the supported scale")
    # Each horizontal strip is a convex combination of A and B, including
    # for a mirrored camera. The common scale can vary by at most 2p/352.
    offsets = [cal["span_mm"] + 16 + RADIUS + d for d in (-75, 0, 98)]
    if not all(0 <= d <= 352 for d in offsets):
        raise ValueError("strip beyond the calibrated interval")
    xs = [cover(a[0] + s * d - p, a[0] + s * d + p) for d in offsets]
    mid = (a[1] + b[1]) / 2
    ys = cover(mid - p - high * RADIUS, mid + p - low * RADIUS)
    strides = sorted({max(1, k) for k in cover(low * RADIUS / 3, high * RADIUS / 3)})
    if (
        min(min(x) for x in xs) < 2
        or max(max(x) for x in xs) >= W - 2
        or min(ys) - 2 * max(strides) < 1
        or max(ys) + 2 * max(strides) >= H - 1
    ):
        raise ValueError("uncertain sampling strips reach the image border")
    broad = list(product(*xs, ys, strides))
    if nominal not in broad:
        raise ValueError("nominal camera outside its own bound")
    broad.remove(nominal)
    return [nominal, *broad]


def luma(rgb, locations):
    if len(rgb) != W * H * 3:
        raise ValueError("need a single 320 by 180 RGB image")
    return bytes((77 * rgb[j] + 150 * rgb[j + 1] + 29 * rgb[j + 2] + 128) >> 8 for j in locations)


class Reader:
    """Only the frame prefix up to the irrevocable decision is visible to this reader."""

    def __init__(self, cal, times, mode="guard"):
        if mode not in ("first", "guard", "live"):
            raise ValueError("unknown camera mode")
        self.mode = mode
        self.times = eligible(times)
        self.last = 24 if mode == "first" else (self.times[-2] // 125 - 1 if len(self.times) > 1 else 0)
        self.geometries = windows(cal, ERROR_PX if mode == "guard" else 0)
        self.index = -1
        self.result = None
        self.seen = []
        self.locations = []
        self.areas = []
        self.groups = []
        cache = {}
        pixels = {}

        def area(x, y, step):
            token = (x, y, step)
            if token not in cache:
                ids = []
                for i in range(-2, 3):
                    for u in (x - 1, x, x + 1):
                        j = 3 * ((y + i * step) * W + u)
                        if j not in pixels:
                            pixels[j] = len(self.locations)
                            self.locations.append(j)
                        ids.append(pixels[j])
                cache[token] = len(self.areas)
                self.areas.append(ids)
            return cache[token]

        for x, m, w, y, step in self.geometries:
            self.groups.append((area(x, y, step), area(m, y, step), area(w, y, step)))
        self.active = self.groups
        self.bg = {k for _, _, k in self.groups}
        self.approach = {}
        self.clear = None

    def finish(self, why):
        advance = why == "all observed"
        ms = next((t for t in self.times if t >= 125 * (self.index + 1)), PRELOADED) if advance else PRELOADED
        self.result = {
            "mode": self.mode,
            "frame": self.index,
            "ms": ms,
            "reason": why,
            "advanced": ms < PRELOADED,
            "crossed": advance,
            "earliest": min(self.seen, default=None),
            "latest": max(self.seen, default=None),
            "events": len(self.seen),
            "windows": len(self.groups),
        }
        return self.result

    def push(self, values):
        if self.result is not None:
            raise ValueError("frame after decision")
        if not isinstance(values, bytes) or len(values) != len(self.locations):
            raise ValueError("missing strip samples")
        self.index += 1
        if self.index == 0:
            self.clear = values
            if any(
                sorted(values[t] for t in a)[7] < 68 for i, a in enumerate(self.areas) if i not in self.bg
            ):
                return self.finish("dark background")
        elif values != self.clear:
            # Identical to a Beam per geometry. Reuse darkening and brightness
            # measurements for overlapping strips. Track approach by the exact
            # pair (approach, background), independent of the line's position.
            diffs = [a - b for a, b in zip(self.clear, values, strict=True)]
            changes = [[diffs[j] for j in ids] for ids in self.areas]
            shifts = {}
            for k in self.bg:
                shift = sorted(changes[k])[7]
                shifts[k] = (
                    None if abs(shift) > 30 or sum(abs(q - shift) > 42 for q in changes[k]) >= 7 else shift
                )
            votes = {
                s: [sum(q >= s + 36 for q in v) >= 5 for v in changes]
                for s in set(shifts.values())
                if s is not None
            }
            fault = None
            active = []
            for group in self.active:
                i, j, k = group
                v = votes.get(shifts[k])
                if v is None:
                    fault = fault or "background changed"
                    continue
                if v[i]:
                    self.approach[i, k] = self.index
                if not v[j]:
                    active.append(group)
                elif self.index < 3 or self.index - self.approach.get((i, k), -6) > 4:
                    fault = fault or "unconfirmed approach"
                else:
                    self.seen.append(self.index)
            self.active = active
            if fault:
                return self.finish(fault)
        if len(self.seen) == len(self.groups):
            return self.finish("all observed")
        if self.index >= self.last:
            return self.finish("keep preloaded brake")
        return None

    def observe(self, rgb):
        samples = luma(rgb, self.locations)
        return samples, self.push(samples)


def replay(cal, times, mode, samples):
    reader = Reader(cal, times, mode)
    for frame in samples:
        reader.push(frame)
    return reader.result or reader.finish("incomplete")
