"""Dry optical counterfactuals. Never turn an unqualified early time into a stock program."""

from __future__ import annotations

from .preload import PRELOADED, eligible

EARLY = (2250, 2400, 2500)


def confirmed(event):
    return (
        event["reason"] == "all observed"
        and event["crossed"] is True
        and event["events"] == event["windows"] > 0
        and event["latest"] == event["frame"]
    )


def request(event, times, *, early=False):
    """Use just the completed observation of this restart. No absolute extension."""
    slots = eligible(times)
    frame = event["frame"]
    if type(frame) is not int or not 0 <= frame <= 23 or event["mode"] != "guard":
        raise ValueError("expected a bounded 8 Hz observation")
    if not confirmed(event):
        return PRELOADED
    if early and frame <= 18:
        return EARLY[max(0, frame - 16)]
    return next((t for t in slots if t >= 125 * (frame + 1)), PRELOADED)


def attempts(first, times):
    """One retry for each simulated method. The live clocks resolve only on that retry."""
    slots = eligible(times)
    if first["mode"] != "first":
        raise ValueError("expected a first film")
    return {
        "repeat": PRELOADED,
        "direct": min(slots, key=lambda t: (abs(t - 2750), t)) if confirmed(first) else PRELOADED,
        "stock": "stock",
        "conditional": "conditional",
        "fixed": 2400,
    }
