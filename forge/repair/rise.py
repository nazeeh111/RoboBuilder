"""A measured rise can choose between two dry comparisons, only after a missed arrival."""

from __future__ import annotations

import math


def action(event, read_height):
    if event["reason"] == "crossing":
        return {"action": "timing", "read": False, "rise_mm": None}
    if event["reason"] != "timeout":
        return {"action": None, "read": False, "rise_mm": None}
    height = read_height()
    if height is not None and (
        type(height) not in (int, float) or not math.isfinite(height) or not 1 <= height <= 500
    ):
        raise ValueError("check the vertical rise in mm")
    choice = None
    if height is not None:
        if height - 3 >= 200:
            choice = "wheels"
        if height + 3 < 200:
            choice = "timing"
    return {"action": choice, "read": True, "rise_mm": height}
