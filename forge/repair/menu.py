"""Public design specifications only. No knowledge of test assignments or retries."""

from __future__ import annotations

import tempfile
from pathlib import Path

from forge.design import bill, check_input
from forge.io import ROOT, STUDY, digest, read, require, sha
from forge.judge import check_binding
from forge.package import exact_verdict, named_spec
from forge.physics import terrain
from forge.repair.chassis import FRAMES, HERE, write_case
from forge.search import projected
from robobuilder import courses
from robobuilder.core.design import Design


def design(key, folder):
    if key.split("-")[0] in FRAMES:
        return write_case(folder, key)
    require(key in read(STUDY / "decision-bank.json")["controls"], "unrecognized stock program")
    return named_spec(key, folder)


def reference(key, path):
    if key.split("-")[0] in FRAMES:
        blob = read(HERE / "qualification.json")
        v = blob["verdicts"][key]
        check_binding(v, path, "ramp", 1)
        require(v["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"), "reference changed")
        return {
            **v,
            "verification": {
                "origin": "recorded",
                "case": key,
                "run": blob["run"],
                "revision": blob["revision"],
            },
        }
    return exact_verdict(path, {"bench": "ramp", "level": 1})


def make(key, folder):
    build, path = design(key, folder)
    d = read(path)
    robot = projected(path, build)
    brake = d["motor_program"][-1]
    require(brake["level"] == "brake", "terminal brake missing")
    if build.family == "twin":
        # Scale the two wheel speeds by the ratio of the published nominal development times.
        # Nothing here is estimated from the performance of M112.
        times = read(STUDY / "baseline.json")["verdicts"]
        ratio = times["pair"]["plain"]["time_s"] / times["twin"]["plain"]["time_s"]
        l_speed = (40.84070449666731 * read(STUDY / "projection.json")["factor"]) * 0.03132 / 3
        robot["omega"] = l_speed * ratio * 3 / robot["radius"]
    gap = d.get("start_gap_mm", -1000 * courses.task("ramp", 1)["start"]["front_x"])
    hardware = {
        k: v for k, v in d.items() if k not in ("name", "description", "motor_program", "start_gap_mm")
    }
    return {
        "key": key,
        "chassis": key.rsplit("-", 1)[0],
        "hardware": digest(hardware),
        "model": robot,
        "gap": gap,
        "sha256": sha(path),
        "wheel": "56145c01" if build.family == "twin" else "32020c01",
        "program": d["motor_program"],
        "bill": bill(Design.load(str(path))),
        "brake": brake["t"],
        "course": terrain("ramp", 1, robot, d.get("start_gap_mm")),
    }


def catalogue(group):
    require(group in ("new", "ridge"), "unknown repair catalogue")
    if group == "new":
        verdicts = read(HERE / "qualification.json")["verdicts"]
        require(set(verdicts) == {f"{h}-{i}" for h in FRAMES for i in range(5)}, "incomplete original gate")
        keys = sorted(k for k, v in verdicts.items() if v["passed"])
    else:
        keys = sorted(read(STUDY / "decision-bank.json")["controls"])
    with tempfile.TemporaryDirectory() as tmp:
        menu = {}
        for key in keys:
            folder = Path(tmp) / key
            row = make(key, folder)
            require(reference(key, folder / "design.json")["passed"], "missing official pass")
            menu[key] = row
    for row in menu.values():
        for other in menu.values():
            require(
                (row["chassis"] == other["chassis"]) == (row["hardware"] == other["hardware"]),
                "chassis changes must be billed",
            )
    return menu


def filter_parts(menu, inventory):
    task = check_input({**read(ROOT / "examples/task.json"), "inventory": inventory})
    return {
        k: v
        for k, v in menu.items()
        if all(n <= task["inventory"].get(pid, 0) for pid, n in v["bill"].items())
    }
