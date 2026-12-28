"""Replay the exact local model transcripts and hidden bank without model files."""

from __future__ import annotations
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from forge.coder import Generator, study
from forge.io import ROOT, STUDY, digest, read, require
from checks.audit import count_ledger


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "out/replay-coder")
    args = parser.parse_args()
    directory = STUDY / "coder"
    cached = read(directory / "completions.json")
    oracle = read(directory / "oracle.json")
    expected = read(directory / "report.json")
    result = study(Generator(cached), args.out, oracle)
    require(result == expected, "exact model replay drift")
    calls = {call for row in result["episodes"] for call in row["model_calls"]}
    require(calls == set(cached), "incomplete or unused transcript")
    count_ledger(result, "active")
    active = [e for e in result["episodes"] if e["arm"] == "learned"]
    hints = [e for e in active if e["hint"]]
    print(
        len(calls),
        "distinct completions",
        len(hints),
        "recommendations",
        sum(len(r["tries"]) > 1 and r["hint"] == r["tries"][-1] for r in hints),
        "followed",
    )
    for k, v in result["summary"].items():
        print(k, v["successes"], v["wasted_chassis"], v["cost_per_task"])
    print("Report", digest(result))


if __name__ == "__main__":
    main()
