"""Two new pinned frames for transferring an optical brake. All dimensions in millimetres."""

from __future__ import annotations

from pathlib import Path

from forge.design import Build
from forge.io import require, save
from forge.repair.compact import layout
from forge.repair.event import SLOTS

SPAN = {"E104": 104, "T112": 112}
INITIAL = 3050
ALLOWED = tuple(sorted((*SLOTS, INITIAL, 3350)))


def draft(frame, ms, folder):
    require(frame in SPAN and type(ms) is int and ms in ALLOWED, "unsupported raised frame or clock slot")
    d = layout("L88", "large")
    d["name"] = frame
    d["description"] = (
        "Two pinned L drives on 16-stud rails, with a second layer of plates under the battery."
    )
    for p in d["parts"]:
        if p["part"] == "32018":
            p["part"] = "3703"
        x = p["pos_mm"][0]
        if x > 0:
            p["pos_mm"][0] += 8
        elif x < 0:
            p["pos_mm"][0] -= 8 if frame == "E104" else 16
    d["motor_program"] = [
        {"motor": "all", "level": 6, "t": 0},
        {"motor": "all", "level": "brake", "t": ms / 1000},
    ]
    return Build("pair", SPAN[frame], "8:24"), save(Path(folder) / "design.json", d)
