"""Hold out an entire deck-length interval for the final numerical comparison."""

from __future__ import annotations

import argparse
from collections import defaultdict, Counter
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.short_deck import cells
from checks.rescue import Bench, guarded, ALL
from checks.learn_agreement import fit
from forge.active import summarize
from forge.agreement import HOME, Policy
from forge.coder import Generator, library, run_episode
from forge.evaluate import ARMS, grouped, intervals, resample
from forge.evidence import SPLIT
from forge.io import ROOT, STUDY, digest, save, read, require

POLICIES = (*ALL, "agreement", "agreement_no_assay")
CACHES = ("linux/completions.json", "spatial/additional.json", "spatial/refined/additional.json")


def compare(oracle, model, out, policy):
    codes, cases = library(out / "programs")
    worlds, observations = cells()
    require(
        set(oracle) == set(worlds) and not set(worlds).intersection(policy.fit["bins"]),
        "coverage or partition error",
    )
    prior = read(STUDY / "decision-bank.json")["prior"]
    episodes = []
    for name, board in sorted(oracle.items()):
        label, seed = name.split("/")
        block = []
        require(set(board) == {k for k, v in cases.items() if v["passed"]}, "missing physical program")
        for arm in POLICIES:
            lab = Bench(board, observations[name])
            args = arm, int(seed), codes, cases, model, lab, prior
            if arm in ARMS:
                result = run_episode(*args)
            elif arm in ALL:
                result = guarded(*args)
            else:
                result = guarded(*args, policy=policy)
            require(
                len(result["tries"]) <= 2
                and result["requests"] <= 1
                and result["cost"] <= 2.300001
                and len(result["official_checks"]) <= 4
                and len(result["model_calls"]) <= 4,
                "resource ceiling exceeded",
            )
            result.update(bench=label)
            block.append(result)
        require(
            len({ep["model_calls"][0] for ep in block}) == len({ep["tries"][0] for ep in block}) == 1,
            "unpaired initial design",
        )
        # No answer about the alternatives was available to a controller during the episode.
        for ep in block:
            ep["attainable"] = any(v["passed"] for v in board.values())
            ep["missed_rescue"] = int(ep["attainable"] and not ep["success"])
        episodes.extend(block)
    by = grouped(episodes, lambda e: e["arm"])
    summary = {}
    for arm, items in by.items():
        summary[arm] = {
            **summarize(items),
            "missed_rescues": sum(r["missed_rescue"] for r in items),
            "attainable": sum(r["attainable"] for r in items),
            "unrecoverable_rebuilds": sum(r["chassis"] > 1 and not r["attainable"] for r in items),
            "singleton": sum(len(r["advice"].get("filtered", [])) == 1 for r in items),
            "inferences": sum(len(r["model_calls"]) for r in items),
            "prompt_tokens": sum(r["prompt_tokens"] for r in items),
            "evaluation_runs": sum(r["eval_runs"] for r in items),
            "invalid": sum("malformed" in r["actions"] for r in items),
        }
    paired = {k: grouped(rows, lambda r: r["bench"]) for k, rows in by.items()}
    draws = defaultdict(list)
    for sample in resample(sorted(paired["direct"])):
        for arm, ref in paired.items():
            if arm == "agreement":
                continue
            for metric in ("success", "cost", "wasted_chassis", "utility", "experiments"):
                delta = [
                    a[metric] - b[metric]
                    for cell in sample
                    for a, b in zip(paired["agreement"][cell], ref[cell], strict=True)
                ]
                draws[f"{arm}/{metric}"].append(sum(delta) / len(delta))
    return {
        "summary": summary,
        "episodes": episodes,
        "observations": digest(oracle),
        "model": digest(policy.fit),
        "agreement_minus_others": intervals(draws),
        "calls": len({k for e in episodes for k in e["model_calls"]}),
    }


def measure(oracle, half):
    require(set(half) == {k for k in oracle if k.endswith("/" + str(SPLIT["seeds"][0]))}, "wrong spot check")
    require(all(row.keys() == oracle[k].keys() for k, row in half.items()), "missing spot check")
    diff = Counter()
    flips = []
    for cell, b in half.items():
        for name, item in b.items():
            before = oracle[cell][name]
            diff["compared"] += 1
            for field in ("passed", "approach_frame", "camera"):
                diff[field] += int(before[field] != item[field])
            if item["passed"] != before["passed"]:
                flips.append([cell, name, before["reason"], item["reason"]])
    return {
        "pairs": len(oracle) * 12,
        "dt": 0.0005,
        "step_changes": dict(diff),
        "switches": flips,
        "outcomes": dict(Counter(row["reason"] for v in oracle.values() for row in v.values())),
    }


def run(out, live=False, export=False):
    out.mkdir(exist_ok=True, parents=True)
    require(fit() == read(HOME / "fit.json"), "development model changed")
    policy = Policy()
    cache = {}
    for p in CACHES:
        more = read(STUDY / p)
        require(not set(more) & cache.keys(), "edited completion")
        cache.update(more)
    if live:
        from checks.spatial import generate

        primary, fine = generate(out, export, 0.0005, groups=cells()[0])
        more = {}
    else:
        primary, fine = read(HOME / "oracle.json"), read(HOME / "half.json")
        more = read(HOME / "additional.json")
    require(not set(more) & cache.keys(), "cross-run overwrite")
    agent = Generator({**cache, **more}, live=live)

    def checkpoint(key):
        more[key] = agent.cache[key]
        save(out / "new.json", more).replace(out / "additional.json")
        if export:
            print("DECK_CALL", json.dumps([key, more[key]], separators=(",", ":")), flush=True)

    agent.checkpoint = checkpoint
    result = compare(primary, agent, out, policy)
    result.update(sensitivity=measure(primary, fine))
    require(set(more) <= {key for e in result["episodes"] for key in e["model_calls"]}, "unused replies")
    if not live:
        require(result == read(HOME / "report.json"), "different short-deck run")
    save(out / "report.json", result)
    print("DECK_RESULT", digest(more), digest(result), len(more), result["sensitivity"]["step_changes"])
    for a, v in result["summary"].items():
        print(
            "DECK_ARM",
            a,
            v["successes"],
            v["wasted_chassis"],
            v["requests"],
            v["missed_rescues"],
            v["total_cost"],
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "out/check-deck")
    p.add_argument("--live", action="store_true")
    a = p.parse_args()
    run(a.out, a.live)
