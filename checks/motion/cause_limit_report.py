"""Post-score paired sensitivity check. Never fill entries in the primary table."""

from __future__ import annotations

import argparse
from pathlib import Path

from checks.motion.beam_record import deposit
from checks.motion.cause_long import LIMIT, ORIGINAL, jobs
from checks.motion.cause_report import HERE, PROBE, SEPARATE, comparison
from forge.io import ROOT, encode, read, require, save, sha

LONG = HERE / "long.json"
SENSITIVITY = HERE / "sensitivity.json"


def alternate(records):
    # Keep whole case pairs even when one side did complete at the earlier limit.
    source = sha(ORIGINAL)
    assignment = jobs()
    rows = read(ORIGINAL)
    names = read(SEPARATE)
    require(len(records) == len(assignment) > 0, "missing or unnecessary runs")
    old = {}
    for (name, model), d in zip(assignment, records, strict=True):
        require(
            d["name"] == name and d["model"] == model and d["source"] == source and d["cap_s"] == LIMIT,
            "changed comparison",
        )
        pair = rows[names[name]["bench"]]["runs"][name]
        previous = pair[model]["crossed"]
        if previous is not None:
            old[name + "/" + model] = [previous, d["result"]["crossed"]]
        pair[model] = d["result"]
    all_rows, score = comparison(rows, read(PROBE))
    return {
        "scope": "Supplement only. Original comparison unchanged.",
        "source": source,
        "history": old,
        "runs": len(records),
        "elapsed_time_limit_s": LIMIT,
        "repeated": [r for r in all_rows if r["case"] in {k for k, m in assignment}],
        "comparison": score,
    }


def merge(folder):
    records = [read(folder / f"long-{i}.json") for i, _ in enumerate(jobs())]
    alternate(records)
    deposit(LONG, encode(records) + b"\n")


def report(out):
    results = alternate(read(LONG))
    p = save(out / SENSITIVITY.name, results)
    if SENSITIVITY.exists():
        require(p.read_bytes() == SENSITIVITY.read_bytes(), "changed sensitivity table")
    print("LONGER PAIRS", results["runs"], results["history"])
    data = results["comparison"]
    print(
        "SENSITIVITY",
        data["paired"],
        data["models"],
        data["paired_difference_pp"],
        data["paired_interval_pp"],
    )
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/long")
    args = p.parse_args()
    if args.merge:
        merge(args.merge)
    report(args.out)
