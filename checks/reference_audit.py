"""Align the unaltered quick self-test with individual published try-zero labels."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.reference_drift import HOME, PROBES, cases
from forge.catalog import evidence_for
from forge.evidence import REF, records
from forge.io import ROOT, digest, read, require, save, sha


def count(rows, forecast):
    known = [r for r in rows if r["first"] is not None]
    passed = [r for r in known if r[forecast]]
    false = sum(r["first"] == "fail" for r in passed)
    missed = sum(not r[forecast] and r["first"] == "pass" for r in known)
    return {
        "known": len(known),
        "accepted": len(passed),
        "false_passes": false,
        "missed_crossings": missed,
        "errors": false + missed,
    }


def run():
    ref = read(HOME / "quick.json")
    rerun = read(HOME / "recheck.json")
    drift = cases()
    cat = records()
    require(
        rerun["runtime"]["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"),
        "recheck parameter file changed",
    )
    require(set(rerun["verdicts"]) == set(drift), "missing disagreements")
    rows = []
    for row in ref["verdicts"]:
        i = row["id"]
        old = cat[i]
        physical = evidence_for(row["task"], read(REF / old["path"]), old["specs"])
        require(physical and physical["submission"] == i, "unmatched program")
        if i in drift:
            record = rerun["verdicts"][i]
            failure = record["checks"][record["probe"]]
            require(
                record["design_sha256"] == old["design_sha256"]
                and record["rules"] == old["rules"]
                and not record["accepted"]
                and not failure["passed"]
                and failure["failure"] in row["reason"]
                and PROBES[i] == record["probe"]
                and record["seed117"] == failure
                and record["checks"]["plain"]["time_s"] == row["time_s"],
                "failure identity changed",
            )
        rows.append(
            {
                "id": i,
                "split": old["split"],
                "sha256": old["design_sha256"],
                "first": physical["numbered_attempts"].get("0"),
                "early_overlap": physical["earlier_overlap"],
                "published": old["sim_pass"],
                "fresh": row["reproduced"],
            }
        )
    return {
        "references": digest(ref),
        "repeat": digest(rerun),
        "cases": rows,
        "counts": {
            label: {which: count(group, which) for which in ("published", "fresh")}
            for label, group in (
                ("available", rows),
                ("no_early_overlap", [r for r in rows if not r["early_overlap"]]),
                ("reserved", [r for r in rows if r["split"] == "reserved"]),
            )
        },
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=ROOT / "out/quick-vs-physical.json")
    result = run()
    save(cli.parse_args().out, result)
    if (HOME / "paired.json").exists():
        require(result == read(HOME / "paired.json"), "changed reference labels")
    print(result["counts"])
