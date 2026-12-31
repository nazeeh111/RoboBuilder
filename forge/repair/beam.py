"""Did the leading tyre reach the landing line? Only pixels, a drawing and the elapsed clock enter."""

from __future__ import annotations

import math

W, H = 320, 180
TIMES = (2250, 2400, 2500, 2650, 2750, 2850, 2900, 3000, 3050, 3150, 3350, 3500, 3650, 3750, 3900, 4000)
LAST = 31
RADIUS = 31.32


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def pixel(value):
    return math.floor(value + 0.5)


def geometry(cal):
    if type(cal) is not dict or set(cal) != {"a", "b", "span_mm"}:
        raise ValueError("use two landing points and the axle spacing")
    a, b, span = cal["a"], cal["b"], cal["span_mm"]
    if any(
        type(p) is not list
        or len(p) != 2
        or not all(number(v) for v in p)
        or not 0 <= p[0] < W
        or not 0 <= p[1] < H
        for p in (a, b)
    ):
        raise ValueError("place both points in the 320 by 180 view")
    scale = (b[0] - a[0]) / 352
    if (
        not 0.12 <= abs(scale) <= 0.40
        or abs(a[1] - b[1]) > 3
        or type(span) is not int
        or span not in (88, 96, 104, 112)
    ):
        raise ValueError("use a level 352 mm landing, a supported span and a fixed side view")
    # Leading tyre at one radius ahead of the front axle when the rear axle
    # has cleared the crest by 16 mm. Sample near hub height above the deck.
    x = a[0] + (span + 16 + RADIUS) * scale
    y = (a[1] + b[1]) / 2 - abs(scale) * RADIUS
    step = max(1, pixel(abs(scale) * RADIUS / 3))
    centres = [pixel(x + scale * d) for d in (-75, 0, 98)]
    levels = [pixel(y) + step * i for i in (-2, -1, 0, 1, 2)]
    if min(levels) < 1 or max(levels) >= H - 1 or min(centres) < 2 or max(centres) >= W - 2:
        raise ValueError("the wheel observation area is outside the image")
    return {"x": centres, "y": levels}


def sample(frame, positions):
    """Fifteen luma values in each of the approach, line and background patches."""
    if len(frame) != W * H * 3:
        raise ValueError("expected a 320 by 180 RGB image")
    patches = []
    for x in positions["x"]:
        line = []
        for y in positions["y"]:
            for p in range(x - 1, x + 2):
                j = 3 * (y * W + p)
                line.append((77 * frame[j] + 150 * frame[j + 1] + 29 * frame[j + 2] + 128) >> 8)
        patches.append(line)
    return patches


def clock(frame):
    if type(frame) is not int or not 0 <= frame <= LAST:
        raise ValueError("frame outside the 8 Hz window")
    return next((t for t in TIMES if t >= (frame + 1) * 125), None)


def event(k, reason):
    return {"frame": k, "reason": reason, "ms": clock(k) if reason == "crossing" else None}


def adjacent(e):
    if e["reason"] not in ("crossing", "timeout"):
        return None
    return 2750 if e["reason"] == "crossing" and e["frame"] * 125 <= 3050 else 3350


class Beam:
    def __init__(self):
        self.empty = None
        self.frame = -1
        self.approach = None
        self.result = None
        self.levels = []

    def push(self, patches):
        if self.result is not None:
            return self.result
        if (
            type(patches) is not list
            or len(patches) != 3
            or any(
                type(v) is not list or len(v) != 15 or not all(type(x) is int and 0 <= x <= 255 for x in v)
                for v in patches
            )
        ):
            raise ValueError("invalid samples")
        self.frame += 1
        k = self.frame
        if k == 0:
            self.empty = [v.copy() for v in patches]
        # The far patch supplies a common brightness change. Use robust votes
        # within each strip so a single pixel, sparkle or gap cannot trigger it.
        drops = [[x - y for x, y in zip(a, b, strict=True)] for a, b in zip(self.empty, patches, strict=True)]
        shift = sorted(drops[2])[7]
        counts = [sum(d - shift >= 36 for d in strip) for strip in drops[:2]]
        self.levels.append([*counts, shift])
        if k == 0 and min(sorted(v)[7] for v in self.empty[:2]) < 68:
            self.result = event(k, "dark background")
        elif abs(shift) > 30 or sum(abs(j - shift) > 42 for j in drops[2]) >= 7:
            self.result = event(k, "background changed")
        elif k > 0:
            if counts[0] >= 5:
                self.approach = k
            if counts[1] >= 5:
                valid = k >= 3 and self.approach is not None and k - self.approach <= 4
                self.result = event(k, "crossing" if valid else "unconfirmed approach")
        if k == LAST and self.result is None:
            self.result = event(k, "timeout")
        return self.result


def decide(patches):
    reader = Beam()
    for values in patches:
        if reader.push(values) is not None:
            break
    return reader.result or event(reader.frame, "incomplete")


def red_event(x, span, crest):
    """Timing comparator for the distinct marked camera."""
    line = pixel((crest + span / 2 + 16) / 5)
    last = None
    for k, v in enumerate(x):
        if (
            type(v) is not int
            or (last is None and abs(5 * v + 25 + RADIUS + span / 2) > 25)
            or (last is not None and abs(last - v) > 20)
        ):
            return event(k, "invalid marker")
        if v >= line:
            return event(k, "crossing")
        if k >= LAST:
            return event(k, "timeout")
        last = v
    return event(len(x) - 1, "incomplete")
