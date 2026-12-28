"""Factor the held-out menu result into first-choice and recovery decisions.

Exploratory, after the primary comparison. There is no training in this file.
Use the frozen policy decision rules and enumerate orders with equal task weights.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from itertools import permutations
from pathlib import Path
from statistics import mean
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.evidence import dataset
from forge.evaluate import DEFAULT_FEE, grouped, intervals, menus, resample
from forge.io import ROOT, STUDY, digest, read, require, save
from forge.policy import correction, diagnose, load_model, probability, revise_distance
from forge.trials import joined, observations, source
from forge.videos import load_signals

ARMS = ("upstream", "direct", "prior_only", "common_first", "rank_only", "learned")
METRICS = ("success", "first_success", "failures", "cost", "requests", "rescued")


def select(arm, order, scores, hidden, motion, model):
    """Only look up the outcome of a proposal after committing its identity."""
    ranking = sorted(order, key=lambda x: scores[x["id"]], reverse=True)
    first = (ranking if arm in ("learned", "rank_only") else order)[0]
    rest = [row for row in order if row["id"] != first["id"]]
    first_pass = hidden[first["id"]]
    action, second = "finish", None
    if not first_pass and rest:
        if arm == "upstream":
            action, second = "order", rest[0]
        elif arm in ("prior_only", "rank_only"):
            action, second = "prior", max(rest, key=lambda x: scores[x["id"]])
        else:
            observed = motion[first["id"]]
            dist = {r["id"]: revise_distance(first, r, observed) for r in rest}
            if arm == "direct":
                action, second = "revise", max(rest, key=lambda r: dist[r["id"]])
            else:
                info = diagnose(
                    model, [({**first, "crossed": False}, observed)], measurement_cost=DEFAULT_FEE
                )
                action = info["action"]
                if action == "correct":
                    estimate = [(r, correction(scores[r["id"]], info)) for r in rest]
                    second, best = max(estimate, key=lambda t: t[1])
                    if best < 0.5:
                        second, action = None, "withhold"
                elif action == "revise":
                    second = max(rest, key=lambda r: scores[r["id"]] + 0.05 * dist[r["id"]])
                else:
                    require(action == "measure", "unsupported decision")
    paid = [first] + ([second] if second else [])
    hit = bool(first_pass or (second and hidden[second["id"]]))
    cost = sum(1 + r["pieces"] / 200 + 0.5 * r["printed"] for r in paid) + DEFAULT_FEE * (action == "measure")
    return {
        "first": first["id"],
        "second": second and second["id"],
        "action": action,
        "success": int(hit),
        "first_success": int(first_pass),
        "requests": int(action == "measure"),
        "rescued": int(hit and not first_pass),
        "cost": cost,
        "failures": len(paid) - hit,
    }


def cases(split, field):
    index = source()
    initial, _, _ = joined(index)
    raw = observations()
    zero = {r["path"]: r for r in index["trials"] if r["use"] == "benchmark" and r["recorded_try"] == 0}
    gallery, _ = dataset("reserved")
    signals = load_signals("reserved", gallery)
    visible, motion, outcomes = [], {}, {}
    for row in gallery:
        k = row["id"]
        r = initial.get(k)
        if split != "gallery" and (not r or r["first"] is None):
            continue
        if split == "strict" and (r["early_overlap"] or r["match"] != "byte"):
            continue
        features = {key: v for key, v in row.items() if key not in ("crossed", "mode")}
        if field == "try_zero":
            t = zero[r["path"]]
            require(raw[t["id"]]["clip"] == t["clip"], "unbound trial video")
            features.update(real_sha256=t["clip"])
            outcomes[k] = r["first"] == "pass"
            motion[k] = {**raw[t["id"]], "pair": digest([features["sim_sha256"], t["clip"]])}
        else:
            outcomes[k] = row["crossed"]
            motion[k] = signals[k]
        features.update(mode="no_cross")
        visible.append(features)
    return visible, motion, outcomes


def estimate(split, field, episode_index):
    visible, motion, outcomes = cases(split, field)
    model = load_model()
    scores = {r["id"]: probability(model, r)["p"] for r in visible}
    candidates, _ = menus(visible)
    per_task = {}
    distinct = {arm: set() for arm in ARMS}
    differences = defaultdict(set)
    validated = set()
    paths = {}
    for (bench, level), menu in sorted(candidates.items()):
        summary = defaultdict(list)
        for order in permutations(menu):
            slate = tuple(r["id"] for r in order)
            trace = {arm: select(arm, order, scores, outcomes, motion, model) for arm in ARMS}
            require(len({trace[arm]["first"] for arm in ARMS[:4]}) == 1, "unpaired start")
            for arm, r in trace.items():
                summary[arm].append(r)
                if not r["first_success"] and len(order) > 1:
                    distinct[arm].add(r["first"])
                # Check every order included in the original seeded run against its exact ledger.
                if (slate, arm) in episode_index:
                    validated.add((slate, arm))
                    saved = episode_index[slate, arm]
                    require(
                        saved["tries"] == [k for k in (r["first"], r["second"]) if k]
                        and saved["success"] == bool(r["success"])
                        and abs(saved["cost"] - r["cost"]) < 1e-8
                        and saved["requests"] == r["requests"],
                        "policy replay drift",
                    )
            for alt in ("prior_only", "direct", "upstream"):
                a, b = trace["common_first"], trace[alt]
                if a["second"] != b["second"]:
                    differences[alt].add(a["first"])
            ref = trace["common_first"]
            if not ref["first_success"]:
                paths.setdefault(ref["first"], set()).add(
                    tuple(
                        (trace[arm]["second"], trace[arm]["action"], trace[arm]["success"])
                        for arm in ARMS[:4]
                    )
                )
        per_task[f"{bench}_L{level}"] = {
            arm: {metric: mean(row[metric] for row in trials) for metric in METRICS}
            for arm, trials in summary.items()
        }
    require(validated == set(episode_index), "some seeded orders were not checked")
    means = {a: {m: mean(t[a][m] for t in per_task.values()) for m in METRICS} for a in ARMS}
    groups = grouped(list(per_task), lambda k: k.rsplit("_L", 1)[0])
    deltas = defaultdict(list)
    for labels in resample(sorted(groups)):
        draws = [per_task[k] for g in labels for k in groups[g]]
        for a, b in (
            ("common_first", "direct"),
            ("common_first", "prior_only"),
            ("learned", "rank_only"),
            ("learned", "direct"),
        ):
            for metric in ("success", "failures", "cost"):
                deltas[f"{a}_minus_{b}/{metric}"].append(
                    mean(row[a][metric] - row[b][metric] for row in draws)
                )
    return {
        "means": means,
        "by_task": per_task,
        "paired_intervals": intervals(deltas),
        "first_failures_with_alternative": sorted(distinct["common_first"]),
        "changed_second_vs": {a: sorted(differences[a]) for a in ("direct", "prior_only", "upstream")},
        "recoveries": {
            k: [dict(zip(ARMS[:4], config, strict=True)) for config in sorted(v, key=repr)]
            for k, v in paths.items()
        },
    }


def run():
    experiment = read(STUDY / "trials/report.json")
    result = {}
    for split, field in (("gallery", "gallery"), ("all", "try_zero"), ("strict", "try_zero")):
        source_report = (
            read(STUDY / "comparison.json")["menu"]
            if split == "gallery"
            else experiment["reserved"][split][field]
        )
        episodes = {(tuple(ep["menu"]), ep["arm"]): ep for ep in source_report["episodes"]}
        result[split] = estimate(split, field, episodes)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "out/matched.json")
    result = run()
    save(parser.parse_args().out, result)
    for key, trial in result.items():
        print(
            key, "task-weighted successes", {arm: round(r["success"], 4) for arm, r in trial["means"].items()}
        )
        print("changed second choices", {arm: len(c) for arm, c in trial["changed_second_vs"].items()})
