"""Short, raised-deck L-drive frames with a choice of matched wheel sets."""

from __future__ import annotations

from pathlib import Path

from forge.design import Build, bill
from forge.io import ROOT, digest, read, require, save, sha
from forge.judge import check_binding
from forge.physics import terrain
from forge.repair.chassis import HERE
from forge.search import projected
from robobuilder.core.design import Design

FRAMES = ("L80", "L88")


def layout(frame, size):
    require(frame in FRAMES and size in ("small", "large"), "unknown short chassis")
    d = Build("pair", 80 if frame == "L80" else 96, "8:24").compile()
    raise_by = 3.2
    d["name"] = frame + "-" + size
    d["description"] = (
        "Short pair of pinned L motors. A second layer under the battery clears the drive housings."
    )
    d["start_gap_mm"] = 25
    for item in d["parts"]:
        p = item["pos_mm"]
        if frame == "L88" and p[0] < 0:
            p[0] += 8
        if item["name"] in ("deck", "battery", "receiver"):
            p[2] += raise_by
        if size == "small":
            p[2] -= 9.72
            if item["part"] == "32020c01":
                item["part"] = "56145c01"
                p[1] = -60.8 if p[1] < 0 else 43.0
        p[2] = round(p[2], 3)
    for side in ("f", "b"):
        source = "sp_row_" + side
        step = "sp_row_top_" + side
        p = next(a for a in d["parts"] if a["name"] == source)
        x, y, z = p["pos_mm"]
        d["parts"].append({**p, "part": "3710", "name": step, "pos_mm": [x, y, round(z + raise_by, 3)]})
        edge = next(e for e in d["connections"] if e["parent"] == source and e["child"] == "deck")
        edge["parent"] = step
        d["connections"].append({"child": step, "parent": source, "kind": "stud", "studs": 4})
    return d


SCHEDULES = {
    "small": ((7, 3.43), (7, 3.75), (7, 4.10), (7, 4.45), (6, 4.16), (6, 4.70)),
    "large": ((7, 2.36), (7, 2.62), (7, 2.94), (7, 3.15), (6, 3.13), (6, 3.46)),
}


def tokens():
    for frame in FRAMES:
        for size, slots in SCHEDULES.items():
            for i in range(len(slots)):
                yield f"{frame}-{size}-{i}"


def draft(key, folder):
    require(key in set(tokens()), "unknown compact program")
    frame, size, i = key.split("-")
    d = layout(frame, size)
    level, brake = SCHEDULES[size][int(i)]
    d["motor_program"] = [
        {"motor": "all", "level": level, "t": 0},
        {"motor": "all", "level": "brake", "t": brake},
    ]
    return Build("pair", int(frame[1:]), "8:24"), save(Path(folder) / "design.json", d)


def reference(key, path):
    r = read(HERE / "compact-edits.json")
    v = r["verdicts"][key]
    check_binding(v, path, "ramp", 1)
    require(v["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"), "parameters changed")
    return {
        **v,
        "verification": {"case": key, "origin": "recorded", "run": r["run"], "revision": r["revision"]},
    }


def catalogue(*, sources=False):
    import tempfile

    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        for key in tokens():
            build, path = draft(key, Path(tmp) / key)
            approved = reference(key, path)["passed"]
            if not approved and not sources:
                continue
            doc = read(path)
            m = projected(path, build)
            result[key] = {
                "key": key,
                "approved": approved,
                "model": m,
                "course": terrain("ramp", 1, m, 25),
                "hardware": digest(
                    {k: v for k, v in doc.items() if k not in ("name", "description", "motor_program")}
                ),
                "chassis": key.rsplit("-", 1)[0],
                "program": doc["motor_program"],
                "wheel": next(p["part"] for p in doc["parts"] if p["name"] == "wheel_fr"),
                "gap": 25,
                "brake": doc["motor_program"][-1]["t"],
                "sha256": sha(path),
                "bill": bill(Design.load(str(path))),
            }
    return result
