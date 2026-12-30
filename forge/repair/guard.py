"""Post-selection evidence. A stop audit may block a handoff, never choose an alternate."""

from __future__ import annotations

from functools import lru_cache

from forge.io import digest, read, require
from forge.repair.chassis import HERE
from forge.repair.engine import propose
from forge.repair.video import Observation

LABELS = {
    "nominal": "Nominal",
    "offset": "1 mm lateral",
    "late": "50 ms late",
    "slow_offset": "Slower drive",
    "fast_offset": "Faster drive",
}


@lru_cache(maxsize=1)
def reference_table():
    records = read(HERE / "full-hold.json")
    require(
        digest(records) == "a34b14393466079c93938c22644f62ff6cb18facd9d3ffc7b65814321d002f85",
        "unexpected independent hold data",
    )
    return records


def stopping(key, identity):
    table = reference_table().get(key)
    if table is None:
        return {
            "status": "unknown",
            "cases": [],
            "message": "No independent five-second Ramp 1 stopping check for these exact bytes. Do not infer a hold from crossing credit.",
        }
    require(
        set(table) == set(LABELS) and all(t["design_sha256"] == identity for t in table.values()),
        "stopping check does not describe this program",
    )
    rows = []
    for name, tag in LABELS.items():
        r = table[name]
        time = r["goal_s"]
        outcome = r["window"]
        rows.append(
            {
                "name": name,
                "label": tag,
                "crossed": r["crossed"],
                "held": r["held"],
                "goal_s": time,
                "brake_s": max(r["brake_s"].values(), default=None),
                "first_loss_s": outcome["first_support_violation_s"] if outcome else None,
                "clearance_mm": outcome["edge_10hz_mm"] if outcome else [],
            }
        )
    n = sum(t["held"] for t in rows)
    q = sum(t["crossed"] for t in rows)
    message = f"Full Ramp 1 model · {q}/5 crossed, {n}/5 held for five seconds."
    if n < 5:
        t = min((a["first_loss_s"] for a in rows if a["first_loss_s"] is not None), default=None)
        message += " Stop before a powered trial."
        if t is not None:
            message += f" First loss of support at {t:g} s in the earliest affected setting."
    else:
        message += " This is one simulated course. Physical support remains unverified."
    return {
        "status": "hold" if n < 5 else "reference_only",
        "held": n,
        "crossed": q,
        "cases": rows,
        "message": message,
    }


def perturb(d, obs, draw):
    if not d.get("motion") or not obs.x or obs.flags:
        return {}
    results = {}
    for offset in (-1, 1):
        text = f"{offset * 5:+d} mm"
        varied = Observation(tuple(n + offset for n in obs.x))
        change = propose(d["first"], varied, draw, d["mode"], d["inventory"])
        results[text] = change.get("chosen")
    return results


def stability(d, obs, draw):
    nearby = perturb(d, obs, draw)
    shifted = sum(item != d.get("chosen") for item in nearby.values())
    reason = None
    if shifted:
        reason = "A 5 mm calibration shift changes the selected action or timing. Recheck the camera origin before changing the robot."
    return {"origin_shift": nearby, "changed": shifted, "warning": reason}


def audit(d, obs, draw, identity=None):
    return {
        "after_selection": True,
        "powered_trial": False,
        "physical_success": None,
        "ruler": stability(d, obs, draw),
        "reference": stopping(d["chosen"], identity) if d.get("chosen") else None,
    }
