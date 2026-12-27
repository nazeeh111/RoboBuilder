"""Paired evaluation over a fixed historical menu. Never extrapolate a filmed outcome."""
from __future__ import annotations

from collections import defaultdict, Counter
from itertools import product
from math import ceil, floor
from random import Random

from .evidence import SPLIT, audit_split, dataset
from .io import ROOT, STUDY, digest, read, require, save, sha
from .policy import (correction, diagnose, load_model, probability, revise_distance,
                     task_key, train)
from .videos import load_signals

ARMS = ("upstream", "direct", "learned")
POLICY_HASHES = ("policy.py", "evaluate.py", "evidence.py", "videos.py", "vision.py")
FIELDS = ("task_success", "waste_per_task", "experiments_per_success",
          "false_pass_rate", "cost_per_task", "cost_per_success", "requests_per_task")
FEES = (.0, .10, .20, .35, .50)
DEFAULT_FEE = .20


def proportion(n, denominator):
    return n / denominator if denominator else None


def quantile(x, fraction):
    if not x:
        return None
    ordered = sorted(x)
    t = fraction*(len(ordered)-1)
    return ordered[floor(t)]*(1-t+floor(t)) + ordered[ceil(t)]*(t-floor(t))


def resample(groups):
    """Exact ordered bootstrap for up to five clusters, otherwise fixed draws."""
    n = len(groups)
    if n <= 5:
        return product(groups, repeat=n)
    rng = Random(8053)
    return (rng.choices(groups, k=n) for _ in range(4096))


def intervals(draws):
    out = {}
    for k, values in draws.items():
        valid = [x for x in values if x is not None]
        out[k] = {"lo": quantile(valid, .025), "hi": quantile(valid, .975),
                  "defined": len(valid), "total": len(values)}
    return out


def grouped(items, key):
    out = defaultdict(list)
    for x in items:
        out[key(x)].append(x)
    return out


def prediction_summary(rows):
    positives = [r for r in rows if r["p"] >= .5]
    failures = sum(not r["observed"] for r in positives)
    return {"n": len(rows), "real_passes": sum(r["observed"] for r in rows),
            "predicted_passes": len(positives), "false_passes": failures,
            "false_pass_rate": proportion(failures, len(positives)),
            "coverage": proportion(len(positives), len(rows)),
            "missed_crossings": sum(r["observed"] and r["p"] < .5 for r in rows),
            "brier": proportion(sum((r["observed"]-r["p"])**2 for r in rows), len(rows))}


def predictions(rows, missing, model):
    predictive = {"upstream": [], "constant": [], "corrected": []}
    for r in rows:
        result = probability(model, r)
        for name, p in (("upstream", 1.), ("constant", model["prevalence"]), ("corrected", result["p"])):
            predictive[name].append({"id": r["id"], "bench": r["bench"], "p": p, "observed": r["crossed"],
                                     **({"leave_group_range": result["leave_group_range"]} if name=="corrected" else {})})
    result = {}
    per_group = {}
    for name, pred in predictive.items():
        groups = grouped(pred, lambda x: x["bench"])
        result[name] = prediction_summary(pred)
        per_group[name] = {k: prediction_summary(v) for k, v in groups.items()}
    draws = defaultdict(list)
    for sample in resample(sorted(per_group["upstream"])):
        n = sum(per_group["upstream"][b]["n"] for b in sample)
        brier = {k: sum(v[b]["brier"]*v[b]["n"] for b in sample)/n for k, v in per_group.items()}
        for k in brier:
            draws[k].append(brier[k])
            denom = sum(per_group[k][b]["predicted_passes"] for b in sample)
            draws[k+"_false_pass_rate"].append(proportion(sum(per_group[k][b]["false_passes"]
                                                               for b in sample), denom))
        for k in ("upstream", "constant"):
            draws["corrected_minus_"+k].append(brier["corrected"]-brier[k])
    n = len(rows)+len(missing)
    hits = sum(r["crossed"] for r in rows)
    # Worst-case scores on the full eligible catalogue, allowing all missing labels to vary.
    bounds = {}
    for name, predictor in (("upstream", lambda r: 1.), ("constant", lambda r: model["prevalence"]),
                            ("corrected", lambda r: probability(model, r)["p"])):
        known = result[name]["brier"]*len(rows)
        unknown = [predictor(r) for r in missing]
        bounds[name] = [(known+sum(f(p**2, (1-p)**2) for p in unknown))/n for f in (min, max)]
    return {"matched": len(rows), "accepted": n, "summary": result, "by_obstacle": per_group,
            "cluster_intervals": intervals(draws), "success_bounds": [hits/n, (hits+len(missing))/n],
            "full_catalogue_brier_bounds": bounds,
            "missing": {r["id"]: r["reason"] for r in missing}, "cases": predictive["corrected"]}


def menus(rows):
    """Same pre-existing fabrication and print rules within an episode. Never choose by outcome."""
    result, omitted = {}, []
    for task, group in grouped(rows, task_key).items():
        options = grouped(group, lambda r: digest([r["rules"], r["path"].endswith("/print.json")]))
        best = min(options, key=lambda k: (-len(options[k]), k))
        chosen = sorted(options[best], key=lambda r:r["id"])
        result[task] = chosen
        omitted.extend(r["id"] for k, rs in options.items() if k != best for r in rs)
    return result, sorted(omitted)


def execute(arm, menu, observations, model, seed, fee=DEFAULT_FEE):
    require(arm in ARMS, "unknown policy")
    require(menu and len({task_key(r) for r in menu}) == 1, "menu is not one task")
    require(len({digest([r["rules"], r["path"].endswith("/print.json")]) for r in menu}) == 1,
            "unequal rules")
    require(len({r["design_sha256"] for r in menu}) == len(menu), "duplicate menu hardware/program")
    remaining = list(menu)
    Random(seed).shuffle(remaining)
    slate = [r["id"] for r in remaining]
    costs, waste, requests, success = 0., 0, 0, False
    bench, level = task_key(menu[0])
    history, actions = [], []
    while remaining and len(history)+requests < 2:
        if arm == "learned":
            estimation = [(r, probability(model, r)["p"]) for r in remaining]
            if history:
                advice = diagnose(model, history, measurement_cost=fee)
                actions.append(advice["action"])
                if advice["action"] == "measure":
                    requests += 1
                    costs += fee
                    break  # this evidence is missing
                if advice["action"] == "correct":
                    estimation = [(r, correction(p, advice)) for r, p in estimation]
                    if max(p for _, p in estimation) < .5:
                        actions.append("withhold")
                        break
                else:
                    last, observation = history[-1]
                    estimation = [(r, p+.05*revise_distance(last, r, observation)) for r, p in estimation]
            candidate = max(estimation, key=lambda rp: rp[1])[0]
        elif arm == "direct" and history:
            last, observation = history[-1]
            actions.append("revise")
            candidate = max(remaining, key=lambda r: revise_distance(last, r, observation))
        else:
            candidate = remaining[0]
        remaining.remove(candidate)
        # This is the only point at which a physical observation becomes available.
        history.append((candidate, observations[candidate["id"]]))
        costs += 1 + candidate["pieces"]/200 + .5*candidate["printed"]
        if candidate["crossed"]:
            success = True
            break
        waste += 1
    return {"arm": arm, "bench": bench, "level": level, "seed": seed, "menu": slate,
            "tries": [r["id"] for r, _ in history], "actions": actions,
            "success": success, "experiments": len(history), "waste": waste, "cost": costs,
            "requests": requests, "unanswered": requests, "slots": len(history)+requests}


def totals(episodes):
    n = len(episodes)
    success = sum(int(r["success"]) for r in episodes)
    experiments = sum(r["experiments"] for r in episodes)
    waste = sum(r["waste"] for r in episodes)
    requests = sum(r["requests"] for r in episodes)
    cost = sum(r["cost"] for r in episodes)
    return {"episodes": n, "successes": success, "failed_builds": waste, "experiments": experiments,
            "requests": requests, "total_cost": cost, "task_success": proportion(success, n),
            "waste_per_task": proportion(waste, n), "experiments_per_success": proportion(experiments, success),
            "false_pass_rate": proportion(waste, experiments), "cost_per_task": proportion(cost, n),
            "cost_per_success": proportion(cost, success), "requests_per_task": proportion(requests, n)}


def compare_policies(episodes):
    arms = grouped(episodes, lambda r:r["arm"])
    require(set(arms) == set(ARMS), "incomplete comparison")
    pairs = grouped(episodes, lambda r: (r["bench"], r["level"], r["seed"]))
    for group in pairs.values():
        require(len(group) == len(ARMS) and {r["arm"] for r in group} == set(ARMS) and
                len({digest(r["menu"]) for r in group}) == 1, "unpaired replay")
    by = {k: grouped(v, lambda r:r["bench"]) for k, v in arms.items()}
    report = {k: totals(v) for k, v in arms.items()}
    by_group = {k: {g: totals(items) for g, items in v.items()} for k, v in by.items()}
    draws = defaultdict(list)
    for sample in resample(sorted(by["learned"])):
        stats = {arm: totals([r for g in sample for r in groups[g]]) for arm, groups in by.items()}
        for metric in FIELDS:
            for arm in ARMS:
                draws[arm+"/"+metric].append(stats[arm][metric])
            for baseline in ("upstream", "direct"):
                a, b = stats["learned"][metric], stats[baseline][metric]
                draws["learned_minus_"+baseline+"/"+metric].append(a-b if None not in (a,b) else None)
    return {"summary": report, "by_obstacle": by_group, "intervals": intervals(draws)}


def replay(rows, observations, model):
    candidates, omitted = menus(rows)
    result = {}
    for fee in FEES:
        trials = [execute(arm, menu, observations, model, seed, fee)
                  for menu in candidates.values() for seed in SPLIT["seeds"] for arm in ARMS]
        result[str(fee)] = totals([r for r in trials if r["arm"] == "learned"])
        if fee == DEFAULT_FEE:
            main = trials
    return {**compare_policies(main), "episodes": main, "fee_sensitivity": result,
            "excluded_by_rules": omitted,
            "menu_sizes": dict(Counter(len(group) for group in candidates.values()))}


def freeze_inputs():
    return {"files": {p: sha(ROOT / "forge" / p) for p in POLICY_HASHES},
            "inputs": {p: sha(STUDY / p) for p in
                       ("model.json", "PROTOCOL.md", "split.json", "ANALYSIS_PLAN.md",
                        "development.json", "motion-development.json", "CONTACT.md")},
            "reference_results": sha(ROOT / "reference_results/results.json")}


def evaluate():
    require(read(STUDY / "freeze.json") == freeze_inputs(), "analysis drift since freeze")
    model = load_model()
    again = train()
    # Ignore harmless last-bit changes in BLAS arithmetic across platforms.
    require(again["ids"] == model["ids"] and again["penalty"] == model["penalty"] and
            max(abs(x-y) for x,y in zip(again["fit"]["weights"], model["fit"]["weights"], strict=True)) < 1e-8,
            "fit could not be reproduced")
    dev, _ = dataset("development")
    rows, missing = dataset("reserved")
    audit_split(dev, rows)
    observations = load_signals("reserved", rows)
    return {"prediction": predictions(rows, missing, model), "menu": replay(rows, observations, model),
            "freeze": digest(freeze_inputs())}
