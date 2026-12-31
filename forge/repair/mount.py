"""One decision after a failed start. The reader sees only the specified landing and prior event."""

from __future__ import annotations

from .beam import TIMES, adjacent, geometry, pixel

FRAMES = {"D112": 112, "SF104": 104}
SMALL = (3120, 3350, 3660)
METHODS = ("repeat", "direct", "timing", "lower", "shift", "fixed", "wheels", "conditional")
RULES = ("repeat", "timing", "lower", "shift", "fixed", "wheels")


def window(cal, small=False):
    master = geometry(cal)
    if not small:
        return master
    p, q = cal["a"], cal["b"]
    scale = (q[0] - p[0]) / 352
    x = p[0] + (cal["span_mm"] + 16 + 21.6) * scale
    y = (p[1] + q[1]) / 2 - abs(scale) * 21.6
    offset = max(1, pixel(abs(scale) * 21.6 / 3))
    return {
        "x": [pixel(x + scale * d) for d in (-75, 0, 98)],
        "y": [pixel(y) + offset * i for i in (-2, -1, 0, 1, 2)],
    }


def release(event, small=False):
    if event["reason"] != "crossing":
        return None
    n = event["frame"]
    if type(n) is not int or not 0 <= n <= 31:
        raise ValueError("bad observed frame")
    return next((t for t in (SMALL if small else TIMES) if t >= (n + 1) * 125), None)


def choose(event):
    if event["reason"] == "crossing":
        return "timing"
    if event["reason"] == "timeout":
        return "wheels"
    return None


def choices(frame, event):
    if frame not in FRAMES:
        raise ValueError("unsupported chassis")
    return {
        "repeat": 3050,
        "direct": adjacent(event),
        "timing": "timing",
        "lower": "lower",
        "shift": "shift" if frame == "D112" else None,
        "fixed": "fixed",
        "wheels": "wheels",
        "conditional": choose(event),
    }


def setup(frame, action):
    if frame not in FRAMES:
        raise ValueError("unsupported chassis")
    if type(action) is int and action in (2750, 3050, 3350):
        return frame, False, 6, action
    if action == "timing":
        return frame, False, 6, None
    if action == "lower":
        return frame, False, 5, 3850
    if action == "shift" and frame == "D112":
        return "SF104", False, 6, 3050
    if action == "fixed":
        return frame, True, 7, 3120
    if action == "wheels":
        return frame, True, 7, None
    raise ValueError("invalid action")
