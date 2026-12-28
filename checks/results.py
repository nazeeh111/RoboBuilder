"""Independently recount the model ledger and uncertainty in the hardware denominator."""

import argparse
from collections import Counter, defaultdict
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.io import STUDY, ROOT, read, require, save
from forge.evaluate import resample, intervals
from forge.active import chassis


def compute(directory):
    folder = STUDY / directory
    report = read(folder / "report.json")
    oracle = read(folder / "oracle.json")
    completions = read(folder / "completions.json")
    avail = Counter(sum(v["passed"] for v in w.values()) for w in oracle.values())
    arms = report["summary"]
    seen = set()
    paired = defaultdict(dict)
    metrics = defaultdict(Counter)
    for trial in report["episodes"]:
        arm, cell, seed = trial["arm"], trial["bench"], trial["seed"]
        group = f"{cell}/{seed}"
        world = oracle[group]
        tried = trial["tries"]
        require(arm not in paired[group] and len(tried) <= 2, "duplicated episode or extra attempt")
        seen.update(trial["model_calls"])
        require(len(trial["model_calls"]) <= 4 and len(trial["official_checks"]) <= 4, "code budget")
        require(set(tried) <= set(trial["official_checks"]), "unjudged proposal")
        require(tried == [k for k in trial["official_checks"] if k in world], "unrecorded accepted design")
        require(not any(world[x]["passed"] for x in tried[:-1]), "kept going past success")
        success = any(world[x]["passed"] for x in tried)
        n = len({chassis(k) for k in tried})
        cost = 0.8 * n + 0.2 * len(tried) + 0.1 * trial["requests"]
        require(
            success == trial["success"] and abs(cost - trial["cost"]) < 1.0e-9 and cost <= 2.3 + 1e-8,
            "observed outcome or accounting error",
        )
        require(n - success == trial["wasted_chassis"], "reprogramming miscount")
        metrics[arm].update(
            successes=int(success),
            wasted_chassis=n - success,
            total_cost=cost,
            new_chassis=n,
            experiments=len(tried),
            failed_builds=len(tried) - success,
            requests=trial["requests"],
            missed=int(not success and any(i["passed"] for i in world.values())),
        )
        paired[group][arm] = trial
    require(set(paired) == set(oracle) and seen == set(completions), "evidence drift")
    for arm, items in metrics.items():
        for k, v in items.items():
            if k != "missed":
                require(abs(arms[arm][k] - v) < 1.0e-8, f"count drift {arm}/{k}")
    for group in paired.values():
        require(
            set(group) == set(arms) and len({v["model_calls"][0] for v in group.values()}) == 1,
            "unmatched model start",
        )
    cells = defaultdict(list)
    for group, items in paired.items():
        cells[group.split("/")[0]].append(items)
    require(all(len(g) == 5 for g in cells.values()), "missing seed")
    deltas = defaultdict(list)
    target = "guard" if "guard" in arms else "learned"
    for sample in resample(sorted(cells)):
        for metric in ("success", "cost", "wasted_chassis", "experiments", "utility"):
            for other in arms:
                if other == target:
                    continue
                differences = [r[target][metric] - r[other][metric] for c in sample for r in cells[c]]
                deltas[f"{target}_minus_{other}/{metric}"].append(sum(differences) / len(differences))
    return {
        "recoverable_count": dict(sorted(avail.items())),
        "episodes": len(paired),
        "unique_completions": len(seen),
        "counts": metrics,
        "cluster_intervals": intervals(deltas),
    }


if __name__ == "__main__":
    result = {k: compute(k) for k in ("coder", "rescue") if (STUDY / k / "report.json").exists()}
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "out/recount.json")
    save(parser.parse_args().out, result)
    for k, info in result.items():
        print(k, info["episodes"], info["recoverable_count"])
        print(
            {
                field: d
                for field, d in info["cluster_intervals"].items()
                if field.endswith("direct/wasted_chassis")
            }
        )
