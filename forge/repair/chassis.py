"""The stock designs and timelines reserved for the new motion test."""

from __future__ import annotations

from pathlib import Path

from forge.design import Build, inspect
from forge.io import ROOT, STUDY, read, require, save
from forge.physics import profile

HERE = STUDY / "motion"
FRAMES = ("F104", "R104", "M112")
DRIVES = ((7, 2.39), (7, 2.60), (7, 2.88), (6, 3.10), (6, 3.35))
SMALL = ((7, 3.12), (7, 3.35), (7, 3.66), (6, 4.05), (6, 4.35))


def new_design(frame: str, number: int) -> dict:
    require(frame in FRAMES and type(number) is int and 0 <= number < 5, "unknown chassis or schedule")
    if frame == "M112":
        design = read(ROOT / "examples/twin.json")
        for part in design["parts"]:
            name = part["name"]
            if name.startswith("front_"):
                part["pos_mm"][0] += 8
            if name.startswith("rear_"):
                part["pos_mm"][0] -= 8
            if name.endswith("_shaftbush0"):
                part["pos_mm"][1] -= 0.25
        for joint in design["connections"]:
            if joint["parent"].endswith("_under") and joint["child"].startswith("rail_"):
                joint["studs"] = 3
        design["description"] = (
            "Two M motors, 43.2 mm wheels, 112 mm wheelbase. Three studs per saddle joint."
        )
        level, brake = SMALL[number]
    else:
        design = read(ROOT / "examples/pair.json")
        for part in design["parts"]:
            if part["part"] == "32018":
                part["part"] = "3703"
            x = part["pos_mm"][0]
            if frame == "F104" and x > 0:
                part["pos_mm"][0] += 8
            if frame == "R104" and x < 0:
                part["pos_mm"][0] -= 8
        end = "front" if frame == "F104" else "rear"
        design["description"] = f"Two L motors on 16-stud rails. The {end} drive is shifted out one stud."
        level, brake = DRIVES[number]
    design["name"] = frame
    design["start_gap_mm"] = 25
    design["motor_program"] = [
        {"t": 0, "motor": "all", "level": level},
        {"t": brake, "motor": "all", "level": "brake"},
    ]
    return design


def write_case(folder: Path, key: str):
    frame, slot = key.split("-")
    require(frame in FRAMES and slot in tuple(map(str, range(5))), "unknown reference candidate")
    build = Build("twin", 112, "8:24") if frame == "M112" else Build("pair", 104, "8:24")
    return build, save(folder / "design.json", new_design(frame, int(slot)))


def submissions(folder: Path):
    task = read(ROOT / "examples/task.json")
    for frame in FRAMES:
        for number in range(5):
            key = f"{frame}-{number}"
            build, path = write_case(folder / key, key)
            report = inspect(path, task)
            require(report["ok"] and not report["warnings"], f"mechanical check failed for {key}")
            require(round(1000 * profile(path)["base"], 5) == build.wheelbase_mm, "wrong axle spacing")
            yield key, path
