"""Unmodified ramp validation of the short, raised-deck families."""

from __future__ import annotations

import argparse
from pathlib import Path

from checks.motion.records import emit
from forge.design import inspect
from forge.io import ROOT, read, require, save, sha
from forge.judge import check_binding, official
from forge.physics import profile
from forge.repair.chassis import HERE
from forge.repair.field import draft, tokens


def run(folder, simulate=False):
    expected = {} if simulate else read(HERE / "camera-edits.json")["verdicts"]
    records = {}
    for key in tokens():
        build, path = draft(key, folder / key)
        v = inspect(path, read(ROOT / "examples/task.json"))
        require(v["ok"] and not v["warnings"] and sum(v["bom"].values()) == 31, "unverified design")
        require(round(profile(path)["base"] * 1000) == build.wheelbase_mm, "wrong span")
        r = official(path, "ramp", 1) if simulate else expected[key]
        check_binding(r, path, "ramp", 1)
        require(
            r["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json")
            and r["validate"]["ok"]
            and not r["review_critical"]
            and len(r["nudges"]) == 2
            and not any(t.get("error") for t in (r["plain"], *r["nudges"])),
            "incomplete reference checks",
        )
        print("MEASURE", key, r["passed"], r["plain"]["failure"], r["plain"]["time_s"], flush=True)
        records[key] = r
    require(len(records) == 24 and (simulate or records == expected), "incomplete gate")
    save(folder / "results.json", records)
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "out/camera-gate")
    parser.add_argument("--simulate", action="store_true")
    args = parser.parse_args()
    emit("camera", run(args.out, args.simulate))
