"""Small, standalone policy. Inputs are first-film evidence, a fitted cutoff and stock-approved slots."""

from __future__ import annotations

EARLY = (2250, 2400, 2500, 2650, 2750)
USUAL = (2850, 2900, 3000, 3150, 3250, 3400, 3500, 3650, 3750, 3900, 4000, 4050)


def score(event):
    if event["reason"] == "timeout":
        return 32
    if event["reason"] == "crossing" and type(event["frame"]) is int and 0 <= event["frame"] <= 31:
        return event["frame"]
    return None


def live_time(event, slots):
    if not set(USUAL).issubset(slots) or not set(slots) <= {*USUAL, *EARLY}:
        raise ValueError("unsupported time bins")
    s = score(event)
    if s is None:
        return None
    if s == 32:
        return 4050
    return min(ms for ms in slots if ms >= 125 * (s + 1))


def choose(event, cutoff, slots):
    if type(cutoff) is not int or not 0 <= cutoff <= 33:
        raise ValueError("unrecognized cutoff")
    s = score(event)
    if s is None:
        return {"mode": "stop", "time_ms": None}
    if s >= cutoff:
        return {"mode": "measure", "time_ms": None}
    return {"mode": "patch", "time_ms": 3350 if s == 32 else live_time(event, slots)}
