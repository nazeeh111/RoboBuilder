"""Additional Ramp 1 qualifications following the recorded motor mount failures."""

from __future__ import annotations

import argparse
from pathlib import Path

from checks.motion.records import emit
from forge.design import inspect
from forge.io import ROOT, read, require, save, sha
from forge.judge import check_binding, official
from forge.repair.chassis import HERE
from forge.repair.wheels import AXLES, assemble

EVENTS = (
    ((0, 5), (3.45, "brake")),
    ((0, 5), (3.85, "brake")),
    ((0, 5), (4.20, "brake")),
    ((0, 4), (4.15, "brake")),
    ((0, 4), (4.60, "brake")),
    ((0, 4), (5.10, "brake")),
    ((0, 4), (1.50, 6), (3.75, "brake")),
    ((0, 4), (1.50, 7), (3.40, "brake")),
)


def candidate(frame, i):
    design = assemble(frame, "large", 0)
    design["motor_program"] = [{"t": t, "motor": "all", "level": level} for t, level in EVENTS[i]]
    return design


def run(folder, simulate=False):
    table = {} if simulate else read(HERE / "gentle-edits.json")["verdicts"]
    records = {}
    for frame in AXLES:
        for i in range(len(EVENTS)):
            token = f"{frame}-large-g{i}"
            path = save(folder / token / "design.json", candidate(frame, i))
            static = inspect(path, read(ROOT / "examples/task.json"))
            require(static["ok"] and not static["warnings"], "unexpected fit or timing")
            verdict = official(path, "ramp", 1) if simulate else table[token]
            check_binding(verdict, path, "ramp", 1)
            require(
                verdict["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"),
                "reference parameters changed",
            )
            require(
                verdict["validate"]["ok"]
                and not verdict["review_critical"]
                and len(verdict["nudges"]) == 2
                and all(not trial.get("error") for trial in (verdict["plain"], *verdict["nudges"])),
                "incomplete test",
            )
            print("MEASURE", token, verdict["passed"], verdict["plain"]["failure"], flush=True)
            records[token] = verdict
    require(len(records) == 16 and (simulate or records == table), "incomplete gentle qualification")
    save(folder / "results.json", records)
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulate", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "out/gentle")
    args = parser.parse_args()
    emit("gentle", run(args.out, args.simulate))
