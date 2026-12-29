"""Transfer to two new short drives. Uses the pre-existing, immutable timing menu."""

from __future__ import annotations

import tempfile
from pathlib import Path

from forge.design import Build, bill
from forge.io import ROOT, digest, read, require, save, sha
from forge.judge import check_binding
from forge.physics import terrain
from forge.repair.chassis import HERE
from forge.repair.compact import SCHEDULES, layout
from forge.search import projected
from robobuilder.core.design import Design

FRAMES = ("K88", "K96")


def tokens():
    return [f"{f}-{s}-{i}" for f in FRAMES for s in SCHEDULES for i in range(6)]


def draft(key, folder):
    require(key in tokens(), "unknown camera-study frame")
    frame, size, no = key.split("-")
    d = layout("L88", size)
    for p in d["parts"]:
        x = p["pos_mm"][0]
        if x < 0:
            p["pos_mm"][0] -= 8
        if x > 0 and frame == "K88":
            p["pos_mm"][0] -= 8
    d["name"] = frame + "-" + size
    level, time = SCHEDULES[size][int(no)]
    d["motor_program"] = [
        {"motor": "all", "level": level, "t": 0},
        {"motor": "all", "level": "brake", "t": time},
    ]
    return Build("pair", int(frame[1:]), "8:24"), save(Path(folder) / "design.json", d)


def reference(key, path):
    result = read(HERE / "camera-edits.json")
    v = result["verdicts"][key]
    check_binding(v, path, "ramp", 1)
    require(v["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"), "parameter drift")
    return {
        **v,
        "verification": {
            "case": key,
            "origin": "recorded",
            "run": result["run"],
            "revision": result["revision"],
        },
    }


def catalogue():
    result = {}
    with tempfile.TemporaryDirectory() as temp:
        for key in tokens():
            build, path = draft(key, Path(temp) / key)
            d = read(path)
            m = projected(path, build)
            result[key] = {
                "key": key,
                "chassis": key.rsplit("-", 1)[0],
                "approved": reference(key, path)["passed"],
                "model": m,
                "gap": 25,
                "course": terrain("ramp", 1, m, 25),
                "program": d["motor_program"],
                "wheel": next(p["part"] for p in d["parts"] if p["name"] == "wheel_fr"),
                "hardware": digest(
                    {k: v for k, v in d.items() if k not in ("name", "description", "motor_program")}
                ),
                "bill": bill(Design.load(str(path))),
                "brake": d["motor_program"][-1]["t"],
                "sha256": sha(path),
            }
    return result
