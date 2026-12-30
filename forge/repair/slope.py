"""Camera braking on a measured slope. Inputs are calibrated hub readings and screened slots only."""

from __future__ import annotations


def adjacent(event):
    if event["reason"] not in ("crossing", "timeout"):
        return None
    return 2750 if event["reason"] == "crossing" and event["frame"] * 125 <= 3050 else 3350


def release(event, allowed):
    """Return the first allowed slot that leaves at least one frame of latency."""
    if event["reason"] != "crossing":
        return None
    if type(event["frame"]) is not int or not 0 <= event["frame"] <= 31:
        raise ValueError("bad sample")
    earliest = (event["frame"] + 1) * 125
    return min((t for t in allowed if t >= earliest), default=None)
