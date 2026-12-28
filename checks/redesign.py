"""Score an unchanged predictor on the authors' own follow-up recordings.

The comparison conditions on an earlier filmed failure AND on publication of
a successful simulated redesign. It cannot estimate a treatment effect.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.redesign_media import HOME, scope
from forge.evaluate import freeze_inputs, grouped, intervals, proportion, resample
from forge.evidence import dataset, key, records
from forge.io import ROOT, STUDY, digest, read, require, save
from forge.policy import correction, diagnose, load_model, probability
from forge.trials import binding, describe_attempts, observations, source

BASES = ("upstream", "constant", "pre", "always_correct", "decision")
INPUTS = {
    "level",
    "pieces",
    "mass_g",
    "sim_s",
    "motors",
    "pins",
    "commands",
    "gears",
    "chains",
    "printed",
    "sim_pass",
}
PRICE = ("retry_cost", "replacement_cost")


def forecast(model, first, clip, suggestion):
    """The only observed label here is the original's failure on take 0."""
    require(set(suggestion) == INPUTS, "post-run data or incomplete redesign")
    require(
        set(first)
        == {
            "bench",
            "level",
            "morphology",
            "sim_pass",
            "crossed",
            "id",
            "sim_sha256",
            "real_sha256",
            "mode",
        },
        "unexpected anchor fields",
    )
    info = diagnose(model, [(first, clip)])
    p = round(probability(model, suggestion)["p"], 12)
    adjusted = round(correction(p, info), 12)
    return {
        "cue": info["motion"],
        "action": info["action"],
        "predictions": {
            "upstream": 1.0,
            "constant": model["prevalence"],
            "pre": p,
            "always_correct": adjusted,
            "decision": adjusted if info["action"] == "correct" else p,
        },
    }


def prepare(index, geometry):
    """Project pre-run variables, binding each original to its own first take."""
    pairs, _ = scope(index)
    require(set(geometry) == pairs.keys(), "incomplete shape projection")
    published = index["designs"]
    model = load_model()
    gallery = {r["id"]: r["sim_sha256"] for r in dataset("reserved")[0]}
    originals = records()
    training = {r["morphology"] for r in dataset("development")[0]}
    takes = observations()
    rows = []
    for path, parent in sorted(pairs.items()):
        v, old, shape = published[path], published[parent], geometry[path]
        i = key(old["obstacle"], int(old["level"][1:]), parent.split("/")[1])
        original = originals[i]
        match = binding(original, old)
        require(
            match and v["morphology"] not in training,
            "invalid ancestor or development shape",
        )
        require(v["design_sha256"] == shape["build"], "wrong shape")
        anchor = [
            t
            for t in index["trials"]
            if t.get("path") == parent and t["recorded_try"] == 0
        ]
        require(len(anchor) == 1, "missing initial take")
        t = anchor[0]
        data = takes[t["id"]]
        require(
            t["identity"]
            and t["sim"] == old["sim_id"]
            and t["clip"] == data["clip"]
            and old["design_sha256"] == data["build"]
            and t["label"] == "fail",
            "expected an exact first failure",
        )
        first = {
            k: original[k] for k in ("id", "morphology", "sim_pass", "bench", "level")
        }
        first.update(
            sim_sha256=gallery[i], real_sha256=t["clip"], crossed=False, mode="no_cross"
        )
        clip = {**data, "pair": digest([gallery[i], t["clip"]])}
        features = {
            "level": original["level"],
            "mass_g": v["mass_g"],
            "pieces": v["n_pieces"],
            "sim_s": v["cross_time_s"],
            "printed": v["print_count"] > 0,
            "sim_pass": v["crossed"],
            **{k: shape[k] for k in ("motors", "pins", "commands", "gears", "chains")},
        }
        first_material = old["n_pieces"] / 200 + 0.5 * (old["print_count"] > 0)
        new_material = features["pieces"] / 200 + 0.5 * features["printed"]
        rows.append(
            {
                "id": i,
                "obstacle": first["bench"],
                "match": match,
                "parent": parent,
                "first_take": t["id"],
                "replacement": path,
                "features": features,
                "retry_cost": 2 + first_material,
                "replacement_cost": 2 + first_material + new_material,
                **forecast(model, first, clip, features),
            }
        )
    return rows


def reveal(index, forecasts, recordings):
    """Only now read the two branches' video measurements and outcomes."""
    _, wanted = scope(index)
    require(set(recordings) == wanted.keys(), "incomplete follow-up video verification")
    for name, ref in wanted.items():
        t = recordings[name]
        require(
            t["clip"] == ref["clip"]
            and t["build"] == index["designs"][ref["path"]]["design_sha256"]
            and t["real"]["frames"] > 0
            and t["size"] > 0,
            "different take or program",
        )
    seen = {v["clip"] for v in index["trials"] if v["use"] == "round1" and v["clip"]}
    batch = grouped((t for t in index["trials"] if t.get("path")), lambda t: t["path"])
    result = []
    for row in forecasts:
        initial = batch[row["parent"]]
        replacement = batch[row["replacement"]]
        zero = describe_attempts(initial)
        follow = describe_attempts(replacement)
        require(
            zero["first"] == "fail" and zero["tries"].get("1") in ("pass", "fail"),
            "retry missing",
        )
        require(
            all(t["id"] in recordings for t in replacement)
            and all(t["id"] in recordings for t in initial if t["recorded_try"] == 1),
            "unmeasured branch",
        )
        overlap = sum(t["clip"] in seen for t in initial + replacement)
        result.append(
            {
                **row,
                "early_overlap": overlap,
                "strict": row["match"] == "byte" and not overlap,
                "retry": zero["tries"]["1"] == "pass",
                "first": None if follow["first"] is None else follow["first"] == "pass",
                "any_pass": follow["any_pass"],
                "redesign_tries": follow["tries"],
                "retry_tape": next(t["id"] for t in initial if t["recorded_try"] == 1),
                "redesign_tapes": {
                    str(t["recorded_try"]): t["id"] for t in replacement
                },
            }
        )
    return result


def losses(rows, truth):
    require(len(rows) == len(truth) and None not in truth, "label unavailable")
    result = {
        k: mean(
            (r["predictions"][k] - v) ** 2 for r, v in zip(rows, truth, strict=True)
        )
        for k in BASES
    }
    for a in ("decision", "always_correct"):
        for b in ("pre", "constant", "upstream"):
            result[a + "_minus_" + b] = result[a] - result[b]
    return result


def compare(rows, truth):
    """Use only a single attempt per branch after the first paid failure."""
    success = sum(truth)
    retry = sum(r["retry"] for r in rows)
    n = len(rows)
    cost_old, cost_new = (sum(r[f] for r in rows) for f in PRICE)
    return {
        "retry_successes": retry,
        "replacement_successes": success,
        "attempts_each": 2 * n,
        "retry_false_passes": 2 * n - retry,
        "replacement_false_passes": 2 * n - success,
        "retry_unsuccessful_geometries": n - retry,
        "replacement_unsuccessful_geometries": 2 * n - success,
        "retry_cost": cost_old,
        "replacement_cost": cost_new,
        "retry_cost_per_success": proportion(cost_old, retry),
        "replacement_cost_per_success": proportion(cost_new, success),
        "retry_tests_per_success": proportion(2 * n, retry),
        "replacement_tests_per_success": proportion(2 * n, success),
        "success_change": (success - retry) / n,
        "unsuccessful_change_per_task": 1 - (success - retry) / n,
        "cost_change_per_task": (cost_new - cost_old) / n,
    }


def summarize(rows, endpoint, fn):
    subset = [r for r in rows if r[endpoint] is not None]
    require(subset, "no observed outcomes")
    groups = grouped(subset, lambda r: r["obstacle"])
    draws = defaultdict(list)
    for order in resample(sorted(groups)):
        sample = [r for k in order for r in groups[k]]
        for k, v in fn(sample, [r[endpoint] for r in sample]).items():
            if fn is losses or "change" in k or "per_success" in k:
                draws[k].append(v)
    # Evaluate contrasts on a shared completion of all missing outcomes.
    completions = defaultdict(list)
    count = len(rows) - len(subset)
    for assignment in product((False, True), repeat=count):
        remaining = iter(assignment)
        truth = [
            r[endpoint] if r[endpoint] is not None else next(remaining) for r in rows
        ]
        for k, v in {
            **fn(rows, truth),
            "success_share": sum(truth) / len(rows),
        }.items():
            completions[k].append(v)
    return {
        "paired": len(subset),
        "missing": [r["id"] for r in rows if r[endpoint] is None],
        "observed_successes": sum(r[endpoint] for r in subset),
        "clusters": len(groups),
        "observed": fn(subset, [r[endpoint] for r in subset]),
        "paired_intervals": intervals(draws),
        "all_case_bounds": {
            k: [min(v), max(v)] if None not in v else None
            for k, v in completions.items()
        },
    }


def run(media):
    require(freeze_inputs() == read(STUDY / "freeze.json"), "frozen analysis changed")
    index = source()
    forecasts = prepare(index, media["designs"])
    rows = reveal(index, forecasts, media["takes"])
    result = {
        "index": digest(index),
        "measurements": digest(media),
        "forecasts": digest(forecasts),
        "cases": rows,
    }
    for name, selected in (("all", rows), ("strict", [r for r in rows if r["strict"]])):
        result[name] = {
            "total": len(selected),
            "actions": dict(Counter(r["action"] for r in selected)),
            "first": summarize(selected, "first", losses),
            "any_pass": summarize(selected, "any_pass", losses),
            "retry_vs_replace": summarize(selected, "first", compare),
        }
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "out/redesign.json")
    args = p.parse_args()
    report = run(read(HOME / "measurements.json"))
    save(args.out, report)
    if (HOME / "report.json").exists():
        previous = read(HOME / "report.json")
        require(previous == report, "redesign replay drift")
    for k in ("all", "strict"):
        r = report[k]
        print(k, r["total"], r["actions"])
        print("try zero", r["first"]["observed_successes"], "of", r["first"]["paired"])
        print("cost and attempts", r["retry_vs_replace"]["observed"])
