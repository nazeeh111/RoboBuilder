"""A sequential, straight-line insertion screen for the Ridge drive.

Use the pinned part poses and the upstream continuous 15-axis box sweep.
The moving part is backed out along its prescribed axis against only the
parts already seated, exactly the time reverse of a straight insertion.
"""

from __future__ import annotations

from math import ceil
from pathlib import Path

import numpy as np

from robobuilder.core.design import Design, axle_through_holes, pin_in_holes, place
from robobuilder.core.dfm import SHRINK, _Geo

from .io import read, require, sha

# Unit vector from the seated origin to the staging position. Pins and
# gears must approach along their axes. All studs are vertical.
SOURCES = {
    "right": (0, -1, 0),
    "left": (0, 1, 0),
    "above": (0, 0, 1),
    "below": (0, 0, -1),
}
EXPLAIN = (
    "Continuous straight translation against earlier pieces, using oriented collision boxes "
    "shrunk by 0.2 mm per face. Listed mating pairs are checked at their seats and omitted "
    "from the sweep. Tooth phase, press force, flex, cables, hands and tools remain untested."
)


def twin_direction(name):
    if name.endswith("_under"):
        return "below"
    if name.endswith(("_axle", "_bush_r", "_wheel_r")):
        return "right"
    if name.endswith(("_shaft", "_pinion", "_gear", "_wheel_l", "_bush_l", "_shaftbush0")):
        return "left"
    require(
        name in ("deck", "receiver", "battery", "rail_l", "rail_r")
        or name.endswith(("_motor", "_fill0", "_fill1")),
        f"unknown twin insertion {name}",
    )
    return "above"


def direction(name):
    if name.startswith("axle_") or name in ("wheel_fl", "wheel_rl", "row_b"):
        return "left"
    if name.startswith("pin") and name[3:].isdigit():
        return "left" if int(name[3:]) % 2 else "right"
    if name.startswith(("shaft_", "gear_", "pinion_", "wheel_")) or name == "row_f":
        return "right"
    require(
        name.startswith(("motor_", "sp_row_")) or name in ("deck", "battery", "receiver"),
        "unrecognized Ridge part",
    )
    return "above"


def fits(raw, parts):
    """Restrict the box solver's final-overlap exceptions to intended mates."""
    allowed = {}
    for edge in raw["connections"]:
        a, b = edge["child"], edge["parent"]
        kind = edge["kind"]
        child, parent = parts[a], parts[b]
        if kind == "pin":
            require(pin_in_holes(child, parent), f"{a} misses {b}")
        elif kind == "hinge":
            require(axle_through_holes(child, parent), f"{a} misses {b}")
        elif kind == "motor":
            require(child.bp.kind == "axle" and parent.bp.kind == "motor", "unexpected drive pair")
        elif kind == "cross":
            require(
                child.bp.kind in ("wheel", "gear", "bush") and parent.bp.kind == "axle",
                "unexpected axle pair",
            )
        else:
            require(kind == "stud", "unverified mating interface")
            continue
        allowed[frozenset((a, b))] = kind
    for g in raw["gear_meshes"]:
        allowed[frozenset((g["gear_a"], g["gear_b"]))] = "tooth mesh"
    for shaft in () if "front_axle" in parts else ("shaft_f", "shaft_r"):
        # This through-hole is not a hinge joint in the simulator. Check it explicitly.
        require(
            axle_through_holes(parts[shaft], parts["row_f"], min_engage=6.0),
            "pinion shaft must pass through the beam",
        )
        allowed[frozenset((shaft, "row_f"))] = "through-hole"
    return allowed


def screen(path: Path, steps):
    data = read(path)
    parts = place(Design.load(str(path)))
    ordered = [name for step in steps for name in step["parts"]]
    twin = "front_axle" in parts
    require(
        len(parts) == len(ordered) == (31 if twin or "sp_row_top_f" in parts else 29)
        and set(ordered) == set(parts),
        "incomplete insertion order",
    )
    geo = _Geo(parts)
    require(SHRINK == 0.2 and all(len(ids) for ids in geo.boxes_of), "incomplete collision geometry")
    mates = fits(data, parts)
    previous = []
    moves = []
    extents = {k: v.aabb() for k, v in parts.items()}
    for step in steps:
        for name in step["parts"]:
            origin = twin_direction(name) if twin else direction(name)
            vector = SOURCES[origin]
            part = parts[name]
            if part.bp.kind in ("pin", "gear", "axle", "wheel", "bush"):
                require(abs(float(np.dot(vector, part.axis()))) > 0.999, f"wrong insertion axis for {name}")
            axis = next(i for i, v in enumerate(vector) if v)
            sign = vector[axis]
            near = min(sign * pt[axis] for pt in extents[name])
            far = max((sign * pt[axis] for k in previous for pt in extents[k]), default=near + 16)
            distance = max(24, ceil(float(far - near + 8) - 1e-7))
            contacts = {}
            for other in previous:
                pair = frozenset((name, other))
                if geo.ov[geo.idx[name], geo.idx[other]]:
                    require(pair in mates, f"unexplained seated overlap of {name} and {other}")
                    contacts[other] = mates[pair]
            if previous:
                travel, hit = geo.first_contact([name], previous, vector, distance)
                if hit:
                    raise ValueError(
                        f"blocked insertion of {name} from {origin} by {hit[1]} at {travel:.2f} mm"
                    )
            moves.append(
                {
                    "part": name,
                    "step": step["number"],
                    "from": origin,
                    "offset_mm": [distance * v for v in vector],
                    "seated_mates": contacts,
                }
            )
            previous.append(name)
    return {"design_sha256": sha(path), "scope": EXPLAIN, "placements": moves}
