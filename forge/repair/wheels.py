"""Reversible 104 mm small-motor frames. A change exchanges the four complete wheels."""

from __future__ import annotations

import tempfile
from pathlib import Path

from forge.design import Build, bill, inspect
from forge.io import ROOT, digest, read, require, save, sha
from forge.judge import check_binding
from forge.physics import profile, terrain
from forge.repair.chassis import HERE, SMALL, new_design
from robobuilder.core.design import Design

AXLES = ("SF104", "SR104")
LARGE = ((7, 2.27), (7, 2.55), (7, 2.84), (6, 2.95), (6, 3.25))
WHEELS = {"small": "56145c01", "large": "32020c01"}


def assemble(frame, size, index):
    require(
        frame in AXLES and size in WHEELS and type(index) is int and index in range(5), "bad wheel proposal"
    )
    source = new_design("M112", index)
    end = "rear" if frame == "SF104" else "front"
    for p in source["parts"]:
        if p["name"].startswith(end + "_"):
            p["pos_mm"][0] += 8 if end == "rear" else -8
        if "_wheel_" in p["name"]:
            p["part"] = WHEELS[size]
        if size == "large":
            p["pos_mm"][2] = round(p["pos_mm"][2] + 9.72, 3)
    for edge in source["connections"]:
        if edge["parent"] == end + "_under" and edge["child"].startswith("rail_"):
            edge["studs"] = 4
    if size == "large":
        level, brake = LARGE[index]
        source["motor_program"] = [
            {"t": 0, "level": level, "motor": "all"},
            {"t": brake, "level": "brake", "motor": "all"},
        ]
    source["name"] = frame + "-" + size
    source["description"] = f"Asymmetric 104 mm twin M drive, {end} module at 48 mm, {size} wheel set."
    return source


def draft(key, folder):
    frame, size, index = key.split("-")
    require(index in "01234" and len(index) == 1, "unknown schedule")
    return Build("twin", 104, "8:24"), save(folder / "design.json", assemble(frame, size, int(index)))


def cases(folder):
    for frame in AXLES:
        for size in WHEELS:
            for i in range(len(SMALL)):
                key = f"{frame}-{size}-{i}"
                _, p = draft(key, folder / key)
                v = inspect(p, read(ROOT / "examples/task.json"))
                require(
                    v["ok"] and not v["warnings"], f"invalid geometry {key} {v['errors']} {v['warnings']}"
                )
                require(round(1000 * profile(p)["base"], 4) == 104, "wrong wheelbase")
                yield key, p


def reference(key, path):
    table = read(HERE / "wheels.json")
    v = table["verdicts"][key]
    check_binding(v, path, "ramp", 1)
    require(v["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"), "gate drift")
    return {
        **v,
        "verification": {
            "case": key,
            "origin": "recorded",
            "run": table["run"],
            "revision": table["revision"],
        },
    }


def catalogue():
    menu = {}
    with tempfile.TemporaryDirectory() as tmp:
        for key in sorted(read(HERE / "wheels.json")["verdicts"]):
            _, p = draft(key, Path(tmp) / key)
            if not reference(key, p)["passed"]:
                continue
            data = read(p)
            m = profile(p)
            # Preserve the calibrated M shaft speed under a wheel-only change.
            m["omega"] = (40.84070449666731 * 0.73) * (0.03132 / 0.0216) * (2.41 / 3.14)
            design = {k: v for k, v in data.items() if k not in ("description", "name", "motor_program")}
            menu[key] = {
                "key": key,
                "model": m,
                "course": terrain("ramp", 1, m, 25),
                "hardware": digest(design),
                "chassis": key.rsplit("-", 1)[0],
                "program": data["motor_program"],
                "wheel": WHEELS[key.split("-")[1]],
                "gap": 25,
                "brake": data["motor_program"][-1]["t"],
                "sha256": sha(p),
                "bill": bill(Design.load(str(p))),
            }
    return menu
