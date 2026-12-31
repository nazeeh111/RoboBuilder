"""Secondary measurement only. Neither intervention choices nor their eligibility depend on this file."""

from checks.containment import accepted
from forge.io import require

METHODS = ("original", "relative", "tight")


def held(row, method):
    require(method in METHODS, "unknown landing check")
    if method == "original" or row.get("omitted"):
        return row["held"]
    if not row["ms"] or not row["complete"] or not row["window"]:
        return False
    w = row["window"]
    radius = 21.6 if row["small"] else 31.32
    if method == "relative":
        offset = 31.32 - radius
        normalized = {
            **w,
            "last_min_height_mm": w["last_min_height_mm"] + offset,
            "last_max_height_mm": w["last_max_height_mm"] + offset,
        }
        return accepted({**row, "window": normalized})
    return (
        held(row, "relative")
        and w["last_min_height_mm"] >= radius - 1.6
        and w["last_max_height_mm"] <= radius + 1.6
    )
