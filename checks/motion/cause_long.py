"""Repeat both plain predictions after an elapsed-time cutoff. Keep the primary table unchanged."""

from __future__ import annotations

import argparse
import os
import subprocess

from checks.motion.cause_probe import (
    HERE,
    PROBE,
    REF,
    ROOT,
    SEPARATE,
    lock,
    records,
    run,
)
from checks.motion.cause_recover import LIMIT
from checks.motion.cause_select import validate
from checks.motion.records import emit
from forge.io import read, require, sha

ORIGINAL = HERE / "separate.json"


def jobs():
    # Select on the numerical failure alone, never on the observed outcome.
    grouped = read(ORIGINAL)
    model = read(PROBE)["probe"]
    cases = read(SEPARATE)
    tasks = []
    for name, entry in sorted(cases.items()):
        row = grouped[entry["bench"]]
        require(row["receipt"] == sha(PROBE) and row["lock"] == lock(), "wrong acquisition")
        pair = row["runs"][name]
        require(set(pair) == {"released", model}, "unexpected pair")
        for m, item in pair.items():
            validate(item, entry["sha256"], m, "plain")
        if any(item["failure"] == "wall-clock limit" for item in pair.values()):
            tasks.extend((name, k) for k in ("released", model))
    return tasks


def execute(n):
    require(int(os.environ["CSIM_WALL_S"]) == LIMIT, "use the same cap on both models")
    require(
        subprocess.check_output(["git", "show", "HEAD:study/cause/separate.json"], cwd=ROOT)
        == ORIGINAL.read_bytes(),
        "commit the original comparison first",
    )
    tasks = jobs()
    require(0 <= n < len(tasks), "unknown assignment")
    name, model = tasks[n]
    row = records()[name]
    path = REF / row["path"]
    item = read(SEPARATE)[name]
    require(
        item == {"bench": row["bench"], "level": row["level"], "sha256": sha(path)} and not row["specs"],
        "changed design",
    )
    result = run(path, row["bench"], row["level"], row["rules"], model, "plain")
    validate(result, item["sha256"], model, "plain")
    emit("long", {"name": name, "model": model, "source": sha(ORIGINAL), "cap_s": LIMIT, "result": result})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--job", type=int)
    args = p.parse_args()
    if args.job is None:
        print(list(range(len(jobs()))))
    else:
        execute(args.job)
