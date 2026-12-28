"""Bind a stopping test to the exact simulated course, placement and motor schedule."""

from __future__ import annotations

from .io import STUDY, digest, read, require

PIN = "fff905b2d273175f00e5818695fc5ffbebd1b96f0e735a1282b78747fd6b91b5"
SCENES = {
    "nominal": [1, 0, 0],
    "low": [0.945, 30, 0],
    "medium": [1.06, 75, 0],
    "high": [1.11, 100, 0],
    "offset": [1, 0, 1],
    "late": [1, 50, 0],
    "slow_offset": [0.97, 65, -1],
    "fast_offset": [1.085, 90, 1],
}


def source():
    data = read(STUDY / "harness/containment.json")
    require(digest(data) == PIN, "changed stopping records")
    return data


def attachment(design_hash, course):
    if course != "ramp_L1":
        return None
    data = source()
    matches = [k for k, cases in data["screen"].items() if cases["nominal"]["design_sha256"] == design_hash]
    if not matches:
        return None
    require(len(matches) == 1, "duplicate stopping checks")
    key = matches[0]
    screen = data["screen"][key]
    confirmation = data["verification"].get(key, {})
    combined = {**screen, **confirmation}
    require(
        all(row["design_sha256"] == design_hash for row in combined.values()), "mixed program measurements"
    )
    a = sum(r["contained"] for r in screen.values())
    b = sum(r["contained"] for r in confirmation.values())
    if key == data["selected"]:
        margin = min(r["window"]["final_edge_mm"] for r in combined.values())
        note = (
            f"Brake at 2.49 s. Simulated wheel support and rest passed {a} of 4 screening and "
            f"{b} of {len(confirmation)} additional conditions. The smallest final wheel-centre "
            f"margin was {margin:.1f} mm. With the 31.32 mm model radius, the front tyre can "
            "extend about 20 mm beyond the deck. Full-body and physical clearance are unverified."
        )
    else:
        note = (
            f"Only {a} of 4 simulated conditions met the five-second wheel-support and rest test. "
            "The high-supply, delayed-command simulation lost front wheel support. "
            "A crossing alone cannot establish stopping clearance."
        )
    return {
        "source_sha256": PIN,
        "design_sha256": design_hash,
        "task": course,
        "program": key,
        "physical_trials": 0,
        "kind": "Recorded MuJoCo simulation only",
        "criteria": "501 samples at 100 Hz from credited goal. All wheel centres on the plateau, "
        "heights at least 20 mm above it, brakes by second four, heights 25 to 37 mm "
        "and at most 3 mm of range per axis in the final second.",
        "fields": ["supply_factor", "extra_delay_ms", "lateral_offset_mm"],
        "conditions": {k: SCENES[k] for k in combined},
        "summary": {
            "selected": key == data["selected"],
            "screen_passes": a,
            "check_passes": b,
            "checks": len(confirmation),
            "note": note,
        },
        "screen": screen,
        "verification": confirmation,
    }
