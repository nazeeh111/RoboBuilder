"""Test the new geometry and slots against the untouched reference course first."""

from __future__ import annotations

import argparse
from pathlib import Path

from checks.motion.records import emit
from forge.assembly import sequence
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, read, require, save, sha
from forge.judge import check_binding, official
from forge.physics import profile
from forge.repair.chassis import HERE
from forge.repair.kit import task
from forge.repair.span import ALLOWED, INITIAL, SPAN
from forge.repair.span import draft as original
from forge.repair.window import EARLY, USUAL

FRAMES = {**SPAN, "G104": 104}
TIMES = tuple(sorted((*ALLOWED, *EARLY)))
TABLE = HERE / "window-gate.json"


def draft(name, ms, folder):
    require(name in FRAMES and type(ms) is int and ms in TIMES, "invalid window")
    b, path = original("E104" if name == "G104" else name, INITIAL, folder)
    d = read(path)
    if name == "G104":
        d["name"] = name
        for part in d["parts"]:
            if part["pos_mm"][0] != 0:
                part["pos_mm"][0] -= 8
    d["motor_program"][-1]["t"] = ms / 1000
    return b, save(path, d)


def approved(gate, name):
    return tuple(ms for ms in (*EARLY, *USUAL) if gate[name][str(ms)]["passed"])


def run(folder, simulate=False):
    base = read(HERE / "landmark-gate.json")
    known = {} if simulate else read(TABLE)
    table = {}
    for key, span in FRAMES.items():
        table[key] = {}
        for ms in TIMES:
            b, p = draft(key, ms, folder / key / str(ms))
            review = inspect(p, task())
            require(
                review["ok"] and not review["warnings"] and sum(review["bom"].values()) == 31,
                "invalid layout",
            )
            if ms == INITIAL:
                require(round(1000 * profile(p)["base"], 4) == span == b.wheelbase_mm, "axle spacing")
                require(
                    len(screen(p, sequence(read(p), b.family, review))["placements"]) == 31,
                    "missing insertions",
                )
            if key in base and str(ms) in base[key]:
                v = base[key][str(ms)]
            else:
                v = official(p, "ramp", 1) if simulate else known[key][str(ms)]
            check_binding(v, p, "ramp", 1)
            require(
                v["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json")
                and v["validate"]["ok"]
                and not v["review_critical"]
                and len(v["nudges"]) == 2
                and not any(r.get("error") for r in (v["plain"], *v["nudges"])),
                "incomplete reference",
            )
            table[key][str(ms)] = v
        print("MEASURE", key, approved(table, key), flush=True)
    require(simulate or table == known, "different gate")
    if simulate:
        save(folder / "gate.json", table)
        emit("window-gate", table)
    return table


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "out/window-gate")
    p.add_argument("--simulate", action="store_true")
    a = p.parse_args()
    run(a.out, a.simulate)
