"""Exact motor and wheel files for a matched two-M-drive experiment."""

from __future__ import annotations

from forge.assembly import sequence
from forge.design import Build, inspect
from forge.insertion import screen
from forge.io import read, require, save, sha
from forge.judge import check_binding
from forge.repair.bare_frame import DEADLINE, robot
from forge.repair.beam import TIMES
from forge.repair.chassis import HERE, new_design
from forge.repair.kit import task
from forge.repair.mount import FRAMES, SMALL
from forge.repair.wheels import assemble


def reference(frame, ms):
    require(frame in FRAMES and ms in SMALL, "wrong small-wheel program")
    i = SMALL.index(ms)
    src, key = ("qualification.json", f"M112-{i}") if frame == "D112" else ("wheels.json", f"SF104-small-{i}")
    v = read(HERE / src)["verdicts"][key]
    require(v["passed"], "unqualified wheel change")
    return v


def design(frame, small, level, ms, home):
    require(frame in FRAMES and type(ms) is int and type(small) is bool, "unknown frame or timer")
    if small:
        require(level == 7 and ms in (*SMALL, DEADLINE), "unsupported small-wheel clock")
        i = SMALL.index(ms) if ms in SMALL else 0
        d = new_design("M112", i) if frame == "D112" else assemble("SF104", "small", i)
        if ms == DEADLINE:
            d["motor_program"][-1]["t"] = DEADLINE / 1000
    else:
        require(
            (level == 6 and ms in (*TIMES, DEADLINE)) or (level == 5 and ms == 3850),
            "unsupported large-wheel clock",
        )
        if frame == "D112":
            _, p = robot(frame, 3050, home)
            d = read(p)
        else:
            d = assemble("SF104", "large", 3)
            d["name"] = frame
        d["motor_program"] = [
            {"t": 0, "motor": "all", "level": level},
            {"t": ms / 1000, "motor": "all", "level": "brake"},
        ]
    path = save(home / "design.json", d)
    require(
        d["motor_program"]
        == [{"t": 0, "motor": "all", "level": level}, {"t": ms / 1000, "motor": "all", "level": "brake"}]
        and d["start_gap_mm"] == 25,
        "incorrect clock or gap",
    )
    if small and ms != DEADLINE:
        check_binding(reference(frame, ms), path, "ramp", 1)
    return Build("twin", FRAMES[frame], "8:24"), path


def token(frame, small, level, ms):
    return f"{frame}/{'small' if small else 'large'}/{level}/{ms}"


def inventory_check(home, full=True):
    signatures = {}
    for name in FRAMES:
        for small, level, times in (
            (True, 7, (*SMALL, DEADLINE)),
            (False, 6, (*TIMES, DEADLINE)),
            (False, 5, (3850,)),
        ):
            for t in times:
                key = token(name, small, level, t)
                b, p = design(name, small, level, t, home / key)
                if full:
                    r = inspect(p, task())
                    require(
                        r["ok"] and not r["warnings"] and sum(r["bom"].values()) == 31, "invalid drive " + key
                    )
                    if t in (3050, 3120):
                        steps = sequence(read(p), b.family, r)
                        require(len(screen(p, steps)["placements"]) == 31, "missing installation path")
                signatures[key] = sha(p)
    return signatures
