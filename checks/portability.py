"""Repeat both precommitted virtual coding studies on a second CPU, with a separate cache."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.rescue import evaluate
from forge.coder import Generator, study
from forge.io import ROOT, STUDY, digest, read, require, save

SOURCE = STUDY / "linux"


def run(folder, live=False, export=False):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    cache = (folder if live else SOURCE) / "completions.json"
    replies = read(cache) if cache.exists() else {}
    model = Generator(replies, live=live)

    def capture(key):
        save(folder / "checkpoint.json", replies).replace(cache)
        if export:
            print("CPU_CALL", json.dumps([key, replies[key]], separators=(",", ":")), flush=True)

    model.checkpoint = capture
    results = {}
    for name in ("coder", "rescue"):
        oracle = read(STUDY / name / "oracle.json")
        if name == "coder":
            result = study(model, folder / name, oracle)
            # An offline cache contains the second study as well. Match the
            # number of distinct calls the first run had actually consumed.
            result["unique_calls"] = len({h for e in result["episodes"] for h in e["model_calls"]})
        else:
            result = evaluate(oracle, model, folder / name)
        save(folder / (name + ".json"), result)
        results[name] = result
        print(
            "CPU_REPORT",
            name,
            digest(result),
            {k: (v["successes"], v["wasted_chassis"]) for k, v in result["summary"].items()},
            flush=True,
        )
        if not live:
            require(result == read(SOURCE / (name + ".json")), f"different {name} replay")
    require(
        set(replies) == {k for s in results.values() for r in s["episodes"] for k in r["model_calls"]},
        "unused CPU call",
    )
    print("CPU_RESULT", digest(replies), len(replies), flush=True)
    return results


def difference(name):
    mac = read(STUDY / name / "report.json")
    linux = read(SOURCE / (name + ".json"))

    def index(report):
        return {(ep["arm"], ep["bench"], ep["seed"]): ep for ep in report["episodes"]}

    base, other = index(mac), index(linux)
    require(base.keys() == other.keys(), "different assignments")
    a = read(STUDY / name / "completions.json")
    b = read(SOURCE / "completions.json")
    common = a.keys() & b.keys()
    require(all(a[k]["seed"] == b[k]["seed"] for k in common), "different CPU seeds")
    by = {}
    for arm in mac["summary"]:
        keys = [k for k in base if k[0] == arm]
        fields = (
            "successes",
            "wasted_chassis",
            "failed_builds",
            "new_chassis",
            "experiments",
            "requests",
            "total_cost",
        )
        by[arm] = {
            "Mac": {k: mac["summary"][arm][k] for k in fields},
            "Linux": {k: linux["summary"][arm][k] for k in fields},
            "same_first": sum(base[k]["tries"][:1] == other[k]["tries"][:1] for k in keys),
            "same_sequence": sum(base[k]["tries"] == other[k]["tries"] for k in keys),
            "same_outcome": sum(base[k]["success"] == other[k]["success"] for k in keys),
            "episodes": len(keys),
        }
    linux_ids = {k for ep in other.values() for k in ep["model_calls"]}
    common = common & linux_ids
    return {
        "arms": by,
        "Mac_calls": len(a),
        "Linux_calls": len(linux_ids),
        "common": len(common),
        "identical": sum(a[k]["source"] == b[k]["source"] for k in common),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=ROOT / "out/second-cpu")
    cli.add_argument("--live", action="store_true")
    args = cli.parse_args()
    run(args.out, args.live)
    if not args.live:
        save(
            args.out / "comparison.json",
            {k: difference(k) for k in ("coder", "rescue") if (STUDY / k / "report.json").exists()},
        )
