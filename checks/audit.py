"""Independent ledger arithmetic, all-order sensitivity and paired physical contrast audit."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from math import factorial, isclose
from pathlib import Path
from random import Random
import statistics as stats
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.io import STUDY, digest, read, require, save


def count_ledger(report, kind):
    actual = {}
    pairs = defaultdict(list)
    filmed = {c["id"]: c for c in read(STUDY / "reserved.json")["cases"] if "crossed" in c}
    from forge.evidence import records

    reference = records()
    for arm, summary in report["summary"].items():
        trials = [t for t in report["episodes"] if t["arm"] == arm]
        totals = Counter()
        for t in trials:
            ids = t["tries"]
            require(
                len(ids) == len(set(ids)) and 1 <= len(ids) <= 2 and set(ids) <= set(t["menu"]),
                "ineligible attempt",
            )
            group = (t["bench"], t["level"], t["seed"])
            pairs[group].append((t["arm"], t["menu"]))
            count = len(ids)
            hits = int(t["success"])
            totals.update(
                episodes=1,
                successes=hits,
                failed_builds=count - hits,
                experiments=count,
                requests=t["requests"],
            )
            if kind == "archive":
                for k in ids:
                    require(
                        k in filmed
                        and reference[k]["split"] == "reserved"
                        and (reference[k]["bench"], reference[k]["level"]) == group[:2],
                        "wrong source episode",
                    )
                require(
                    not any(filmed[k]["crossed"] for k in ids[:-1])
                    and filmed[ids[-1]]["crossed"] == t["success"],
                    "credited a different build",
                )
                require(count + t["requests"] <= 2, "request budget exceeded")
                cost = (
                    sum(1 + reference[k]["pieces"] / 200 + 0.5 * reference[k]["printed"] for k in ids)
                    + 0.2 * t["requests"]
                )
            elif kind == "active":
                hardware = {k.rsplit("-", 1)[0] for k in ids}
                cost = 0.8 * len(hardware) + 0.2 * count + 0.1 * t["requests"]
                totals.update(new_chassis=len(hardware), wasted_chassis=len(hardware) - hits)
                require(t["requests"] <= 1 and cost <= 2.30 + 1e-8, "active budget exceeded")
            else:
                cost = count + 0.2 * t["requests"]
                require(cost <= 2.20 + 1e-8, "virtual budget exceeded")
            require(isclose(cost, t["cost"], abs_tol=1e-9), "episode cost mismatch")
            totals.update(total_cost=cost)
        for field, amount in totals.items():
            require(isclose(amount, summary[field], abs_tol=1e-9), f"{kind}/{arm}/{field}")
        require(
            isclose(totals["experiments"] / totals["successes"], summary["experiments_per_success"]),
            "incorrect cost denominator",
        )
        actual[arm] = dict(totals)
    for group, trials in pairs.items():
        require(
            sorted(arm for arm, _ in trials) == sorted(report["summary"])
            and len({tuple(menu) for _, menu in trials}) == 1,
            f"unpaired {group}",
        )
    return actual


def stress_order():
    """All possible menu permutations with each task weighted equally. No refitting."""
    from forge.evidence import dataset, SPLIT
    from forge.evaluate import ARMS, execute, menus, totals
    from forge.policy import load_model
    from forge.videos import load_signals

    rows, _ = dataset("reserved")
    choices, _ = menus(rows)
    signals = load_signals("reserved", rows)
    model = load_model()
    per_task = {}
    for (bench, level), menu in sorted(choices.items()):
        # Find one seed for each order, since the locked replay API takes a seed.
        order_seeds = {}
        for seed in range(10000):
            idx = list(range(len(menu)))
            Random(seed).shuffle(idx)
            order_seeds.setdefault(tuple(idx), seed)
            if len(order_seeds) == factorial(len(menu)):
                break
        require(len(order_seeds) == factorial(len(menu)), "incomplete enumeration")
        per_task[f"{bench}_L{level}"] = {}
        for arm in ARMS:
            result = totals([execute(arm, menu, signals, model, seed) for seed in order_seeds.values()])
            per_task[f"{bench}_L{level}"][arm] = {
                k: result[k]
                for k in ("episodes", "task_success", "waste_per_task", "cost_per_task", "requests_per_task")
            }
    fields = ("task_success", "waste_per_task", "cost_per_task", "requests_per_task")
    means = {a: {k: stats.mean(row[a][k] for row in per_task.values()) for k in fields} for a in ARMS}
    influence = {}
    for bench in SPLIT["reserved"]:
        others = [v for k, v in per_task.items() if not k.startswith(bench + "_L")]
        influence[bench] = {a: {k: stats.mean(r[a][k] for r in others) for k in fields} for a in ARMS}
    return {"all_order_means": means, "task_balanced": per_task, "drop_one_obstacle": influence}


def contacts():
    from checks.contact_probe import contrast, sample
    from forge.evidence import dataset
    import json
    import hashlib

    probe_sha = hashlib.sha256((json.dumps(contrast(), indent=2, sort_keys=True) + "\n").encode()).hexdigest()
    out = {}
    for split in ("development", "reserved"):
        run = read(STUDY / f"probe-{split}.json")
        observed = {r["id"]: r for r in dataset(split)[0]}
        nominal = probe = 0
        cases = []
        require([r["id"] for r in run["cases"]] == [r["id"] for r in sample(split)], "swapped intervention")
        for row in run["cases"]:
            field = observed[row["id"]]
            require(
                row["probe_sha256"] == probe_sha and row["design_sha256"] == field["design_sha256"],
                "probe drift",
            )
            for k in ("probe", "nominal"):
                require(
                    not row[k]["diverged"] and not row[k]["error"] and type(row[k]["crossed"]) is bool,
                    "probe unknown",
                )
            y = field["crossed"]
            nominal += int(row["nominal"]["crossed"] != y)
            probe += int(row["probe"]["crossed"] != y)
            cases.append(
                {
                    "id": row["id"],
                    "observed": y,
                    "nominal": row["nominal"]["crossed"],
                    "lower_grip": row["probe"]["crossed"],
                }
            )
        out[split] = {"nominal_errors": nominal, "lower_grip_errors": probe, "cases": cases}
    out["promote"] = all(
        out[s]["lower_grip_errors"] < out[s]["nominal_errors"]
        and not any(r["observed"] and r["nominal"] and not r["lower_grip"] for r in out[s]["cases"])
        for s in ("development", "reserved")
    )
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=Path("out/audit.json"))
    args = p.parse_args()
    comparison = read(STUDY / "comparison.json")
    split = read(STUDY / "split.json")
    coverage = Counter(c["id"].split("-")[0] for c in comparison["prediction"]["cases"])
    require(set(coverage) == set(split["reserved"]), "incorrect reservation")
    audit = {
        "archive": count_ledger(comparison["menu"], "archive"),
        "virtual": count_ledger(read(STUDY / "virtual.json"), "virtual"),
        "active": count_ledger(read(STUDY / "active.json"), "active"),
        "contact": contacts(),
        "order": stress_order(),
    }
    save(args.out, audit)
    print("All ledgers reconcile. Contact change eligible:", audit["contact"]["promote"])
    print(audit["order"]["all_order_means"])
    print("Audit digest", digest(audit))


if __name__ == "__main__":
    main()
