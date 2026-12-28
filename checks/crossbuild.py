"""Stress the frozen shared-error adjustment on different physical builds.

Exploratory. Use the original residual and diagnosis without fitting. One
failure initiates one forecast for each eligible *other* design of that
task. Equal weight to tasks, then failures within task, then other designs.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.matched import cases
from forge.evaluate import freeze_inputs, grouped, intervals, menus, resample
from forge.io import ROOT, STUDY, read, require, save
from forge.policy import correction, diagnose, load_model, probability


def predict(visible, anchor, measurement, model):
    """Prediction only sees the anchor's paid observation and design-side features."""
    require(not any("crossed" in r or "first" in r for r in visible), "target label in features")
    evidence = diagnose(model, [({**anchor, "crossed": False}, measurement)])
    pairs = []
    for target in visible:
        if target["morphology"] == anchor["morphology"]:
            continue
        require(
            target["design_sha256"] != anchor["design_sha256"]
            and target["real_sha256"] != anchor["real_sha256"],
            "reused robot or observation",
        )
        p = probability(model, target)["p"]
        altered = correction(p, evidence)
        pairs.append(
            {
                "target": target["id"],
                "nominal": 1.0,
                "constant": model["prevalence"],
                "pre": p,
                "force_adjustment": altered,
                "decision": altered if evidence["action"] == "correct" else p,
            }
        )
    return {
        "failed_build": anchor["id"],
        "cue": evidence["motion"],
        "decision": evidence["action"],
        "shared_failure_proxy": evidence["shared_failure_proxy"],
        "forecasts": pairs,
    }


def score_task(group):
    fields = ("nominal", "constant", "pre", "force_adjustment", "decision")
    stats = {
        k: mean(mean((f[k] - f["observed"]) ** 2 for f in row["forecasts"]) for row in group) for k in fields
    }
    for k in ("force_adjustment", "decision"):
        stats[k + "_minus_pre"] = stats[k] - stats["pre"]
    return stats


def evaluate(subset):
    visible, motion, outcomes = cases(subset, "gallery" if subset == "gallery" else "try_zero")
    options, _ = menus(visible)
    model = load_model()
    rows = []
    excluded = []
    for (bench, level), menu in sorted(options.items()):
        for anchor in menu:
            if outcomes[anchor["id"]]:
                continue
            r = predict(menu, anchor, motion[anchor["id"]], model)
            if not r["forecasts"]:
                excluded.append(anchor["id"])
                continue
            # No peer outcome is consulted until every probability for this anchor is fixed.
            for item in r["forecasts"]:
                item["observed"] = outcomes[item["target"]]
            rows.append({**r, "obstacle": bench, "task": f"{bench}_L{level}"})
    require(rows, "no independent physical peers")
    tasks = grouped(rows, lambda r: r["task"])
    per_task = {k: score_task(rs) for k, rs in tasks.items()}
    metrics = list(next(iter(per_task.values())))
    summary = {k: mean(r[k] for r in per_task.values()) for k in metrics}
    groups = grouped(per_task, lambda s: s.rsplit("_L", 1)[0])
    samples = defaultdict(list)
    for sample in resample(sorted(groups)):
        for metric in metrics:
            samples[metric].append(mean(per_task[name][metric] for b in sample for name in groups[b]))
    return {
        "tasks": len(per_task),
        "groups": len(groups),
        "failures": len(rows),
        "no_independent_target": excluded,
        "pairs": sum(len(r["forecasts"]) for r in rows),
        "unique_targets": len({p["target"] for r in rows for p in r["forecasts"]}),
        "actions": dict(Counter(r["decision"] for r in rows)),
        "task_balanced_brier": summary,
        "cluster_intervals": intervals(samples),
        "per_task": per_task,
        "diagnoses": rows,
    }


def run():
    require(freeze_inputs() == read(STUDY / "freeze.json"), "frozen inputs changed")
    return {k: evaluate(k) for k in ("all", "strict", "gallery")}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "out/crossbuild.json")
    out = p.parse_args().out
    r = run()
    save(out, r)
    for k, v in r.items():
        print(k, {f: v[f] for f in ("tasks", "groups", "failures", "pairs", "unique_targets", "actions")})
        print("Brier", {n: round(x, 5) for n, x in v["task_balanced_brier"].items()})
        print("Forced adjustment minus prior", v["cluster_intervals"]["force_adjustment_minus_pre"])
