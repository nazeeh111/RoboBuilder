"""Explain differences between matched controller decisions after the experiment.

Never used by a proposer. The visible failure signal is separated from the
hidden response table. The latter is supplied only to hindsight scoring.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.rescue import cells
from forge.active import chassis
from forge.io import ROOT, STUDY, digest, read, require, save
from forge.rescue import bin_reading, decide


def explain(first, observation, prior, sensor, reading):
    """Reconcile the decision using the one permitted measurement, if any."""
    require(set(observation) == {"camera", "approach_frame"}, "unexpected hindsight input")
    advice = decide(sorted(next(iter(prior.values()))), first, observation, prior)
    require(sensor == advice.get("request"), "unregistered measurement")
    require((sensor is None) == (reading is None), "unpaid information")
    after = advice if not sensor else advice["after"][reading]
    return {
        "before": advice["choices"],
        "after": after["choices"],
        "predicted_gain": None if not sensor else advice["net_value"][sensor],
        "prior_scores": advice.get("success", {}),
        "scores": after.get("success", {}),
        "support": advice["support"],
    }


def evaluate(reference, truth, prior):
    rows = {}
    groups = defaultdict(dict)
    for e in reference["episodes"]:
        key = str(e["bench"]) + "/" + str(e["seed"])
        require(e["arm"] not in groups[key], "duplicate assignment")
        groups[key][e["arm"]] = e
    conditions, sensors = cells()
    require(set(groups) == set(conditions) == set(truth), "missing setting")
    counts = Counter()
    for key, arms in sorted(groups.items()):
        (first,) = {v["tries"][0] for v in arms.values()}
        original = truth[key][first]
        if original["passed"]:
            require(all(e["success"] and e["tries"] == [first] for e in arms.values()), "paid after success")
            counts["first"] += 1
            continue
        actual, other = arms["guard"], arms["guard_no_assay"]
        visible = {k: original[k] for k in ("camera", "approach_frame")}
        advice = actual["advice"]
        request = next(
            (v.removeprefix("measure_") for v in actual["actions"] if v.startswith("measure_")), None
        )
        signal = advice.get("signal")
        decision = explain(first, visible, prior, request, signal)
        require(
            (sensors[key].get(request) == signal)
            and (actual["requests"] == int(bool(request)))
            and (not other["requests"])
            and decision["after"] == advice["filtered"]
            and decision["before"] == other["advice"]["filtered"],
            "measurement, budget or grammar drift",
        )
        picks = actual["tries"][1:]
        require(
            not picks and not decision["after"] or len(picks) == 1 and picks[0] in decision["after"],
            "ineligible action",
        )
        # Hindsight starts here. No labels or nuisance parameters enter explain().
        candidates = truth[key]
        winners = sorted(p for p, row in candidates.items() if row["passed"])
        kind = (
            "no_solution"
            if not winners
            else ("same" if any(chassis(k) == chassis(first) for k in winners) else "replacement")
        )
        correct = None
        if request:
            hidden = conditions[key][0]
            correct = signal == bin_reading(request, hidden.grip if request == "grip" else hidden.power)
            counts["readings"] += 1
            counts["incorrect"] += int(not correct)
            counts["changed_choices"] += int(decision["after"] != decision["before"])
            counts["changed_attempt"] += int(actual["tries"] != other["tries"])
            counts["changed_result"] += int(actual["success"] != other["success"])
            counts["removed_all_winners"] += int(
                bool(set(decision["before"]) & set(winners)) and not set(decision["after"]) & set(winners)
            )
        counts[kind] += 1
        counts["rebuilds"] += int(actual["chassis"] == 2)
        counts["futile_rebuilds"] += int(actual["chassis"] == 2 and not winners)
        counts["futile_correct"] += int(actual["chassis"] == 2 and not winners and correct is True)
        rows[key] = {
            "first": first,
            "selected": picks[0] if picks else None,
            "without_sensor": other["tries"][1] if len(other["tries"]) == 2 else None,
            "visible": visible,
            "sensor": request,
            "signal": signal,
            **decision,
            "hindsight": {
                "kind": kind,
                "correct_reading": correct,
                "winning_programs": winners,
                "outcomes": {k: v["reason"] for k, v in sorted(candidates.items())},
                "utility_change": round(actual["utility"] - other["utility"], 6),
            },
        }
    require(counts["first"] + len(rows) == len(conditions), "dropped assignment")
    return {"counts": counts, "failures": rows, "report": digest(reference), "oracle": digest(truth)}


def analyze():
    prior = read(STUDY / "decision-bank.json")["prior"]
    truth = read(STUDY / "rescue/oracle.json")
    return {
        host: evaluate(read(STUDY / path), truth, prior)
        for host, path in (("mac", "rescue/report.json"), ("linux", "linux/rescue.json"))
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=ROOT / "out/decisions.json")
    args = cli.parse_args()
    result = analyze()
    for k, v in result.items():
        print(k, dict(v["counts"]))
    save(args.out, result)
