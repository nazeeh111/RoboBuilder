"""Paired tests across the planar and spatial stress rigs. No new physical evidence."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.rescue import cells, evaluate
from forge.coder import Generator
from forge.evidence import SPLIT
from forge.evaluate import grouped, resample, intervals
from forge.io import ROOT, STUDY, digest, read, require, save, sha

EVIDENCE = STUDY / "spatial"


def sensitivity(base, space, fine):
    expected = cells()[0]
    require(set(base) == set(space) == set(expected), "wrong hidden cells")
    require(
        set(fine) == {x for x in expected if x.endswith("/" + str(SPLIT["seeds"][0]))}, "unpaired refinement"
    )
    controls = set(read(STUDY / "decision-bank.json")["controls"])
    table = Counter()
    reasons = Counter()
    by_program = defaultdict(Counter)
    checks = Counter()
    cells_by_key = defaultdict(Counter)
    disagreement = []
    peak_y = 0
    peak_roll = 0
    for name in sorted(space):
        group = name.split("/")[0]
        require(set(base[name]) == set(space[name]) == controls, "wrong candidate set")
        if name in fine:
            require(set(fine[name]) == controls, "missing step checks")
        for k in sorted(space[name]):
            a, b = base[name][k], space[name][k]
            pair = ("pass" if a["passed"] else "fail") + "_to_" + ("pass" if b["passed"] else "fail")
            table[pair] += 1
            by_program[k][pair] += 1
            cells_by_key[group][pair] += 1
            reasons[b["reason"]] += 1
            peak_y = max(peak_y, b["lateral_mm"])
            peak_roll = max(peak_roll, b["roll_deg"])
            require(
                b["camera"] in ("pass", "blocked", "long", "short", "tip")
                and (b["camera"] == "pass") == b["passed"]
                and b["track_px"],
                "invalid recording",
            )
            if name in fine:
                r = fine[name][k]
                checks["checks"] += 1
                checks["pass_switches"] += int(b["passed"] != r["passed"])
                checks["cue_switches"] += int(b["camera"] != r["camera"])
                checks["timing_switches"] += int(b["approach_frame"] != r["approach_frame"])
                if r["passed"] != b["passed"]:
                    disagreement.append([name, k, b["reason"], r["reason"]])
    draws = defaultdict(list)
    for sample in resample(sorted(cells_by_key)):
        during = sum((cells_by_key[g] for g in sample), Counter())
        n = sum(during.values())
        draws["changed_share"].append((during["pass_to_fail"] + during["fail_to_pass"]) / n)
        draws["spatial_minus_planar"].append((during["fail_to_pass"] - during["pass_to_fail"]) / n)
    return {
        "pairs": dict(table),
        "reasons": dict(reasons),
        "by_cell": cells_by_key,
        "by_program": by_program,
        "intervals": intervals(draws),
        "peak_roll_deg": peak_roll,
        "peak_lateral_mm": peak_y,
        "refinement": dict(checks),
        "switches": disagreement,
    }


def portability(report, control):
    def pairs(r):
        return {(x["bench"], x["seed"], x["arm"]): x for x in r["episodes"]}

    a, b = pairs(report), pairs(control)
    require(a.keys() == b.keys(), "incomplete comparison")
    groups = grouped(a, lambda k: k[2])
    change = {}
    for arm, keys in groups.items():
        require(
            all(
                a[k]["model_calls"][0] == b[k]["model_calls"][0] and a[k]["tries"][:1] == b[k]["tries"][:1]
                for k in keys
            ),
            "different starting program for second engine",
        )
        change[arm] = {
            "episodes": len(keys),
            "same_attempts": sum(a[k]["tries"] == b[k]["tries"] for k in keys),
            "solves_lost": sum(b[k]["success"] and not a[k]["success"] for k in keys),
            "solves_gained": sum(a[k]["success"] and not b[k]["success"] for k in keys),
            "chassis_difference": sum(a[k]["wasted_chassis"] - b[k]["wasted_chassis"] for k in keys),
        }
    return change


def run(folder, live=False, export=False, refined=False):
    source = EVIDENCE / "refined" if refined else EVIDENCE
    folder.mkdir(parents=True, exist_ok=True)
    if live:
        from checks.spatial import generate

        primary, fine = generate(folder, export, 0.0005 if refined else 0.001)
    else:
        primary, fine = read(source / "oracle.json"), read(source / "half.json")
    contrast = sensitivity(read(STUDY / "rescue/oracle.json"), primary, fine)
    print("SPATIAL_SHIFT", contrast["pairs"], contrast["reasons"], contrast["refinement"], flush=True)
    cache = read(STUDY / "linux/completions.json")
    if refined:
        cache.update(read(EVIDENCE / "additional.json"))
    new = {} if live else read(source / "additional.json")
    require(not set(new) & cache.keys(), "altered Linux reply")
    model = Generator({**cache, **new}, live=live)

    def checkpoint(key):
        new[key] = model.cache[key]
        save(folder / "current.json", new).replace(folder / "additional.json")
        if export:
            print("SPATIAL_CALL", json.dumps([key, new[key]], separators=(",", ":")), flush=True)

    model.checkpoint = checkpoint
    result = evaluate(primary, model, folder)
    require(
        set(new) <= {key for r in result["episodes"] for key in r["model_calls"]}, "unused additional call"
    )
    comparison = portability(result, read(STUDY / "linux/rescue.json"))
    bundled = {
        **contrast,
        "against_planar": comparison,
        "additional": digest(new),
        "shared_bank": sha(STUDY / "linux/completions.json"),
    }
    if refined:
        previous = read(EVIDENCE / "oracle.json")
        repeated = read(EVIDENCE / "half.json")
        bundled.update(
            half_step_against_previous=sensitivity(previous, primary, fine),
            repeat_switches=sum(
                primary[n][k]["passed"] != v["passed"] for n, q in repeated.items() for k, v in q.items()
            ),
            against_coarser=portability(result, read(EVIDENCE / "report.json")),
            reused_spatial_replies=sha(EVIDENCE / "additional.json"),
        )
    if not live:
        require(
            result == read(source / "report.json") and bundled == read(source / "sensitivity.json"),
            "different cross-solver results",
        )
    save(folder / "sensitivity.json", bundled)
    save(folder / "report.json", result)
    print("SPATIAL_COMPARISON", digest(new), digest(bundled), digest(result), len(new))
    for arm, v in result["summary"].items():
        print(
            "SPATIAL_ARM",
            arm,
            v["successes"],
            v["wasted_chassis"],
            v["requests"],
            v["total_cost"],
            v["missed_rescues"],
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=ROOT / "out/replay-spatial")
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--refined", action="store_true")
    a = cli.parse_args()
    run(a.out, live=a.live, refined=a.refined)
