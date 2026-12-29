"""Reversible exchanges, explicit assembly paths and an exact, replayable design patch."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from math import ceil
from pathlib import Path

from forge.assembly import sequence
from forge.design import bill
from forge.insertion import EXPLAIN, SOURCES, direction, screen, twin_direction
from forge.io import digest, read, require, sha
from robobuilder.core.design import Design, place
from robobuilder.core.dfm import _Geo


def hardware(d):
    return {k: v for k, v in d.items() if k not in ("description", "name", "start_gap_mm", "motor_program")}


def uses(d):
    return {p["name"]: p for p in d["parts"]}


def operations(old, new):
    """A small RFC 6902 subset. Include each prior value so application can fail closed."""
    for key in sorted(set(old) | set(new)):
        require("/" not in key and "~" not in key, "unsupported field name")
        pointer = "/" + key
        if key not in old:
            yield {"op": "add", "path": pointer, "value": new[key]}
        elif key not in new:
            yield {"op": "test", "path": pointer, "value": old[key]}
            yield {"op": "remove", "path": pointer}
        elif digest(old[key]) != digest(new[key]):
            yield {"op": "test", "path": pointer, "value": old[key]}
            yield {"op": "replace", "path": pointer, "value": new[key]}


def apply(path, patch):
    require(sha(path) == patch["source_sha256"], "wrong starting design version")
    obj = read(path)
    for instruction in patch["operations"]:
        pointer = instruction["path"]
        require(pointer.startswith("/") and pointer.count("/") == 1, "invalid pointer")
        k = pointer[1:]
        op = instruction["op"]
        if op == "test":
            require(k in obj and digest(obj[k]) == digest(instruction["value"]), "old field changed")
        elif op == "remove":
            del obj[k]
        elif op in ("add", "replace"):
            require((k in obj) == (op == "replace"), "patch shape mismatch")
            obj[k] = deepcopy(instruction["value"])
        else:
            raise ValueError("unknown operation")
    require(digest(obj) == patch["target_digest"], "wrong destination")
    return obj


def wheel_paths(path):
    """Back each wheel out against every *other* installed part, including the power stack."""
    parts = place(Design.load(str(path)))
    geometry = _Geo(parts)
    twin = "front_axle" in parts
    names = sorted(k for k in parts if parts[k].bp.kind == "wheel")
    require(len(names) == 4, "expected four wheels")
    moves = []
    for name in names:
        side = twin_direction(name) if twin else direction(name)
        vec = SOURCES[side]
        sign = vec[1]
        require(abs(parts[name].axis()[1]) > 0.999 and parts[name].p[1] * sign > 0, "wrong hub axis")
        others = [k for k in parts if k != name]
        seats = {k for k in others if geometry.ov[geometry.idx[name], geometry.idx[k]]}
        require(
            seats <= {name.split("_")[0] + "_axle" if twin else "axle_" + name[6]},
            "unexplained seated interference",
        )
        near = min(sign * v[1] for v in parts[name].aabb())
        far = max(sign * v[1] for k in others for v in parts[k].aabb())
        travel = ceil(float(far - near) + 10)
        distance, hit = geometry.first_contact([name], others, vec, travel)
        require(not hit, f"wheel path blocked at {distance} mm by {hit}")
        moves.append({"part": name, "from": side, "offset_mm": [0, sign * travel, 0], "against": len(others)})
    return moves


def placement_delta(a, b):
    before, after = uses(a), uses(b)
    changes = []
    for name in sorted(before.keys() | after.keys()):
        p, q = before.get(name), after.get(name)
        if p == q:
            continue
        diff = (
            None
            if p is None or q is None
            else [round(y - x, 4) for x, y in zip(p["pos_mm"], q["pos_mm"], strict=True)]
        )
        changes.append({"name": name, "from": p, "to": q, "shift_mm": diff})
    return changes


def rail_move(a, b):
    old, new = uses(a), uses(b)
    require(set(old) == set(new), "unknown module layout")
    front, rear = (new[k]["pos_mm"][0] for k in ("axle_f", "axle_r"))
    length = {"32018": 14, "3703": 16}[new["row_f"]["part"]]
    result = []
    for end, x, label, sign in (("f", front, "front", 1), ("r", rear, "rear", -1)):
        inset = (length / 2 - 1) - sign * x / 8
        require(
            inset in (0, 1) and new["motor_" + end]["pos_mm"][0] == x - 16 * sign, "unsupported beam layout"
        )
        i = int(1 + inset)
        result.append(
            f"At the {label} end move the module from X = {old['axle_' + end]['pos_mm'][0]:g} to {x:g} mm at the axle. "
            f"Count holes inward from that end. Use hole {i} for the axle, {i + 1} and {i + 3} for pins, {i + 2} for the socket. "
            f"Set the motor at X = {x - 16 * sign:g} mm."
        )
    return [
        "Isolate power and label the motor leads. Lift off the receiver, battery, deck and both spacers. Keep left and right wheels separate.",
        "Remove the wheels. Pull both 24-tooth gears to the right and slide the long axles out to the left. Remove the two pinions and short shafts to the right.",
        f"Release both beams from the pins. Keep each group of four pins on its motor. Prepare two 1×{length} beams ({new['row_f']['part']}) with studs up.",
        *result,
        "Press the right beam onto the socket side, then the left. Check 64 mm between beam centres. Refit the short shafts and pinions, then long axles and 24-tooth gears. Keep a little backlash.",
        "Restore the right wheels outside the gears and reverse the left wheels. Follow steps 6–9 in after/ASSEMBLY.md for hub positions and the centre stack. Keep power isolated.",
    ]


def exchange(source, target, old_build, new_build, old_report, new_report):
    a, b = read(source), read(target)
    b0 = Counter(bill(Design.load(str(source))))
    b1 = Counter(bill(Design.load(str(target))))
    require(b0 == old_report["bom"] and b1 == new_report["bom"], "parts accounting mismatch")
    kept = b0 & b1
    diff = placement_delta(a, b)
    patch = {
        "source_sha256": sha(source),
        "target_sha256": sha(target),
        "target_digest": digest(b),
        "operations": list(operations(a, b)),
    }
    require(apply(source, patch) == b, "patch does not reconstruct the qualified program")
    change = {
        "pick": dict(b1 - b0),
        "return": dict(b0 - b1),
        "reuse": dict(kept),
        "reused": sum(kept.values()),
        "source_parts": sum(b0.values()),
        "target_parts": sum(b1.values()),
        "placements": diff,
        "previous": old_report["schedule"]["ir"],
        "next": new_report["schedule"]["ir"],
        "program_before": a["motor_program"],
        "program_after": b["motor_program"],
    }
    before = sequence(a, old_build.family, old_report)
    after = sequence(b, new_build.family, new_report)
    if hardware(a) == hardware(b):
        require(not diff and b0 == b1, "hardware changed on a program-only edit")
        return patch, {
            **change,
            "kind": "program",
            "steps": [
                "Leave every part and plug in place. Check the gap from the leading edge.",
                "Replace the complete motor timeline with after/program.json. Inspect both outputs with the dry player before any trial.",
            ],
        }
    if "sp_row_top_f" in uses(a) and "sp_row_top_f" in uses(b):
        require(
            b0 - b1 == Counter({"56145c01": 4}) and b1 - b0 == Counter({"32020c01": 4}),
            "expected a full matched wheel set",
        )
        for d in diff:
            p, q = d["from"], d["to"]
            require(
                p["name"] == q["name"]
                and d["shift_mm"][0] == 0
                and d["shift_mm"][2] == 9.72
                and p.get("yaw_deg", 0) == q.get("yaw_deg", 0),
                "unexpected pose change",
            )
            if not d["name"].startswith("wheel_"):
                require(d["shift_mm"][1] == 0 and p["part"] == q["part"], "another piece moved")
        return patch, {
            **change,
            "kind": "wheels",
            "steps": [
                "Disconnect the battery. Support both rails with the tyres above the bench. Keep the pinions, 24-tooth gears, receiver, motor plugs and deck in place.",
                "Hold the long axles at Y = −8 mm. Pull the four 56145c01 wheels straight off their ends. Put the four old wheels aside together.",
                "Fit two complete 32020c01 wheels on the right, yaw 0°, hub origin Y = −56 mm. Reverse the left pair to yaw 180°, Y = +38.5 mm. All four hubs move inwards. Keep the axles centred.",
                "Set the robot on a flat surface. It should sit 9.72 mm higher. Check gear clearance, end play, frame squareness and a complete hand rotation. Stop if anything binds. Use the revised timeline.",
            ],
            "access": {"scope": EXPLAIN, "remove": wheel_paths(source), "install": wheel_paths(target)},
        }
    if old_build.family == new_build.family == "twin":
        require(
            b0 - b1 == Counter({"56145c01": 4}) and b1 - b0 == Counter({"32020c01": 4}),
            "unexpected wheel substitution",
        )
        for d in diff:
            p, q = d["from"], d["to"]
            require(
                d["shift_mm"] == [0, 0, 9.72] and p.get("yaw_deg", 0) == q.get("yaw_deg", 0),
                "wheelbase or orientation changed",
            )
        return patch, {
            **change,
            "kind": "wheels",
            "steps": [
                "Disconnect power. Support the two rails on a flat jig so all tyres clear the bench. Keep the deck, motors, bushes, gears and axles in place.",
                "Pull the four 56145c01 wheels straight out along their own axles. Hold the axles centred. Keep all four old wheels together.",
                "Slide on four complete 32020c01 wheels from their respective sides. Target Y = ±50 mm at the hub origins, yaw 0° on both sides. No spacer is required. The chassis rises 9.72 mm on its tyres.",
                "Check both gears and all four tyres for rubbing through a full rotation. Check the motor mounts. Stop for looseness or contact. Use the new timing below.",
            ],
            "access": {"scope": EXPLAIN, "remove": wheel_paths(source), "install": wheel_paths(target)},
        }
    same = old_build.family == new_build.family == "pair"
    steps = (
        rail_move(a, b)
        if same
        else [
            "Isolate the power. This is a complete frame change. Reverse the source sequence in before-assembly.json. Sort the recovered pieces by ID.",
            "Separate the returns, then add the listed parts from stock. Follow after/ASSEMBLY.md from step 1. Check each motor type and its receiver polarity.",
        ]
    )
    return patch, {
        **change,
        "kind": "rails" if same else "frame",
        "steps": steps,
        "access": {
            "scope": EXPLAIN
            + " The complete strip and build paths are checked individually. Keeping pins attached to a disconnected motor is a manual convenience.",
            "remove": list(reversed(screen(Path(source), before)["placements"])),
            "install": screen(Path(target), after)["placements"],
        },
    }
