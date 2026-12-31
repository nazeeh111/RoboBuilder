"""Compile the two registered 31-piece layouts for dry simulation."""

from __future__ import annotations

from forge.design import Build
from forge.io import require, save
from forge.repair.beam import TIMES
from forge.repair.chassis import new_design
from forge.repair.compact import layout

FRAMES = {"B88": 88, "D112": 112}
WHEELS = {
    "B88": ("wheel_fr", "wheel_fl", "wheel_rr", "wheel_rl"),
    "D112": ("front_wheel_r", "front_wheel_l", "rear_wheel_r", "rear_wheel_l"),
}
INITIAL = 3050
DEADLINE = 4050


def robot(name, t, home):
    require(name in FRAMES and type(t) is int and t in (*TIMES, DEADLINE), "unsupported frame or time")
    if name == "B88":
        d = layout("L88", "large")
        for p in d["parts"]:
            if p["part"] == "32018":
                p["part"] = "3703"
        family = "pair"
        d["description"] = (
            "Raised 88 mm drive on two 16-stud beams. Rear drive is one stud nearer the centre."
        )
    else:
        d = new_design("M112", 2)
        for p in d["parts"]:
            p["pos_mm"][2] = round(p["pos_mm"][2] + 9.72, 3)
            if "_wheel_" in p["name"]:
                p["part"] = "32020c01"
        family = "twin"
        d["description"] = "Two M drives and four large tyres on a 112 mm wheelbase."
    d["name"] = name
    d["start_gap_mm"] = 25
    d["motor_program"] = [
        {"motor": "all", "t": 0, "level": 6},
        {"motor": "all", "t": t / 1000, "level": "brake"},
    ]
    return Build(family, FRAMES[name], "8:24"), save(home / "design.json", d)
