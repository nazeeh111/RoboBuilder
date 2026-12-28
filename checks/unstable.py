"""Conditionally drop the non-reproducing historical passes and rerun whole task blocks.

This is an exclusion sensitivity, never an eligibility rule for estimating
headline performance. Most reference designs were not re-simulated.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.archive_coder import Coder, compare
from checks.matched import cases
from checks.reference_drift import HOME
from checks.reference_drift import cases as changed_cases
from forge.evaluate import freeze_inputs, predictions, replay
from forge.io import ROOT, STUDY, digest, read, require, save
from forge.policy import load_model


def altered(slates, original, dropped):
    def index(rows):
        return {(e["bench"], e["level"], e["arm"], e["seed"]): e for e in rows}

    actual, baseline = index(slates), index(original)
    require(actual.keys() == baseline.keys(), "do not remove an assigned task")
    modified = []
    for k, r in actual.items():
        old = baseline[k]
        require(not dropped.intersection(r["menu"]), "removed design still eligible")
        if dropped.intersection(old["menu"]):
            require(
                set(r["menu"]) == set(old["menu"]) - dropped, "other changes to menu"
            )
            modified.append(r)
        else:
            require(old == r, "unrelated task changed")
    return modified


def contrast(revised, baseline, omit):
    modified = altered(revised["episodes"], baseline["episodes"], omit)
    changed = {
        k: sum(
            k == e["arm"] and bool(omit.intersection(e["tries"]))
            for e in baseline["episodes"]
        )
        for k in baseline["summary"]
    }
    return {
        "previous_uses": changed,
        "summary": revised["summary"],
        "paired_intervals": revised["intervals"],
        "new_episodes_for_changed_tasks": modified,
    }


def fixed(subset, omit):
    physical = subset != "gallery"
    visible, camera, outcomes = cases(subset, "try_zero" if physical else "gallery")
    rows = [{**r, "crossed": outcomes[r["id"]]} for r in visible if r["id"] not in omit]
    original = (
        read(STUDY / "trials/report.json")["reserved"][subset]["try_zero"]
        if physical
        else read(STUDY / "comparison.json")["menu"]
    )
    model = load_model()
    result = replay(rows, camera, model)
    scores = predictions(rows, [], model)
    return {
        **contrast(result, original, omit),
        "observed_builds": len(rows),
        "prediction": scores["summary"],
        "false_pass_interval": scores["cluster_intervals"]["upstream_false_pass_rate"],
    }


def run(folder, *, live=False):
    require(freeze_inputs() == read(STUDY / "freeze.json"), "original fit drift")
    omit = set(changed_cases())
    main = read(STUDY / "archive-coder/report.json")
    initial = read(STUDY / "archive-coder/completions.json")
    extra = {} if live else read(HOME / "additional.json")
    require(not initial.keys() & extra.keys(), "cannot replace existing responses")
    model = Coder({**initial, **extra}, live=live)

    def record(key):
        extra[key] = model.cache[key]
        save(folder / "additional.json", extra)
        print(
            "DRIFT_CALL",
            json.dumps([key, extra[key]], separators=(",", ":")),
            flush=True,
        )

    model.checkpoint = record
    fixed_policy = {k: fixed(k, omit) for k in ("gallery", "all", "strict")}
    retrieved = {}
    needed = set()
    for label, original in main.items():
        result = compare(label, model, omit=omit)
        retrieved[label] = contrast(result, original, omit)
        needed.update(h for r in result["episodes"] for h in r["model_calls"])
    require(set(extra) == needed - initial.keys(), "extra or missing model call")
    output = {"omitted": sorted(omit), "fixed": fixed_policy, "coder": retrieved}
    save(folder / "sensitivity.json", output)
    if not live and (HOME / "sensitivity.json").exists():
        require(output == read(HOME / "sensitivity.json"), "sensitivity drift")
    print("DRIFT_REPLAY", digest(extra), len(extra), digest(output), flush=True)
    for k, v in {
        **fixed_policy,
        **{"coder_" + key: tab for key, tab in retrieved.items()},
    }.items():
        print(
            k,
            v["previous_uses"],
            {a: (z["successes"], z["failed_builds"]) for a, z in v["summary"].items()},
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "out/unstable")
    run(p.parse_args().out)
