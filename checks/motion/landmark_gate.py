"""Gate every reachable brake branch before collecting custom course trajectories."""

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
from forge.repair.span import ALLOWED, SPAN, draft

GATE = HERE / "landmark-gate.json"


def run(folder, simulate=False):
    expected = None if simulate else read(GATE)
    table = {}
    for key, span in SPAN.items():
        table[key] = {}
        for ms in ALLOWED:
            b, path = draft(key, ms, folder / key / str(ms))
            review = inspect(path, task())
            require(
                review["ok"] and not review["warnings"] and sum(review["bom"].values()) == 31,
                "invalid layout",
            )
            require(round(1000 * profile(path)["base"], 4) == span == b.wheelbase_mm, "wrong span")
            if ms == ALLOWED[0]:
                steps = sequence(read(path), b.family, review)
                require(len(screen(path, steps)["placements"]) == 31, "missing insertions")
            result = official(path, "ramp", 1) if simulate else expected[key][str(ms)]
            check_binding(result, path, "ramp", 1)
            require(
                result["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json")
                and result["validate"]["ok"]
                and not result["review_critical"]
                and len(result["nudges"]) == 2
                and not any(r.get("error") for r in (result["plain"], *result["nudges"])),
                "missing gate",
            )
            print("MEASURE gate", key, ms, result["passed"], flush=True)
            table[key][str(ms)] = result
    require(simulate or table == expected, "unexpected extra program")
    if simulate:
        save(folder / "gate.json", table)
        emit("landmark-gate", table)
    return table


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "out/landmark-gate")
    p.add_argument("--simulate", action="store_true")
    args = p.parse_args()
    run(args.out, args.simulate)
