"""Register schedules, simulate a separate flat roll, freeze choices, then evaluate on unseen ramp runs."""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random
from statistics import mean
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.containment import RATE, SELECT, VERIFY, WHEELS, accepted, rig, simulate_one
from forge.design import Build, draft, inspect, schedule
from forge.evaluate import intervals, proportion, resample
from forge.io import ROOT, STUDY, digest, read, require, save, sha
from forge.judge import check_binding, official
from forge.landing import source
from forge.package import exact_verdict, named_spec
from forge.preflight import FEE, PRIOR, REWARD, STD, Selector, cleared

NAMES = {"d0": "pair-96-8x24-d0", "d4": "pair-96-8x24-d4"}
POLICIES = ("fixed", "blind", "always", "value")
SEEDS = read(STUDY / "split.json")["seeds"]


def cases():
    rng = Random(992803)
    scenarios = {}
    for group, (a, b) in (("controlled", (0.985, 1.025)), ("uncertain", (0.941, 1.114))):
        cols = []
        for lo, hi in [(a, b), (0, 0.110), (-0.0015, 0.0015)]:
            col = [lo + (hi - lo) * (i + rng.random()) / 8 for i in range(8)]
            rng.shuffle(col)
            cols.append(col)
        for j, s in enumerate(zip(*cols, strict=True)):
            scenarios[f"{group}-{j}"] = list(s)
    require(
        len({tuple(s) for s in scenarios.values()} - set(SELECT.values()) - set(VERIFY.values())) == 16,
        "reused operating condition",
    )
    return scenarios


def programs(folder, saved=None):
    task = read(ROOT / "examples/task.json")
    designs = {k: named_spec(name, folder / k)[1] for k, name in NAMES.items()}
    alt = draft(Build("pair", 96, "8:24"), schedule(2.39), 25, folder / "early.json")
    for p in (*designs.values(), alt):
        require(inspect(p, task)["ok"], "unapproved configuration")
    for p in designs.values():
        require(exact_verdict(p, task)["passed"], "existing program lost acceptance")
    test = official(alt, "ramp", 1) if saved is None else check_binding(saved, alt, "ramp", 1)
    require(test["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"), "stale early verdict")
    require(
        "plain" in test and not any(q.get("error") for q in (test["plain"], *test["nudges"])),
        "nominal program error",
    )
    if test["passed"]:
        designs["early"] = alt
    require(
        len({digest({k: v for k, v in read(p).items() if k != "motor_program"}) for p in designs.values()})
        == 1,
        "hardware or starting gap differs",
    )
    return designs, test


def diagnostic(task):
    name, params, path, expected = task
    sim = rig(path, expected, params, setback=0.25)
    r = sim.run(t_max=0.52, stop_on_result=False, fps=RATE)
    require(not r["diverged"] and r["t_end"] >= 0.519, "incomplete calibration roll")

    def sample(t):
        frame = min(sim.record, key=lambda f: abs(f["t"] - t))
        require(abs(frame["t"] - t) < 0.001, "missing time mark")
        return [frame["parts"][wheel][0][0] for wheel in WHEELS]

    start = sample(0.0)
    end = sample(0.5)
    leftmost = min(q["parts"][wheel][0][0] for q in sim.record for wheel in WHEELS)
    rightmost = max(q["parts"][wheel][0][0] for q in sim.record for wheel in WHEELS)
    require(leftmost > -0.468 and rightmost < -0.032, "diagnostic not on level approach")
    return name, {
        "mm": round(1000 * (mean(end) - mean(start)), 6),
        "extent_mm": [round(leftmost * 1000, 4), round(rightmost * 1000, 4)],
    }


def train(screen, rolls):
    require(
        rolls.keys() == SELECT.keys() and all(set(r) == SELECT.keys() for r in screen.values()),
        "only four earlier conditions may train",
    )
    table = {
        k: {"mm": rolls[k]["mm"], "labels": {a: cleared(v[k])["success"] for a, v in screen.items()}}
        for k in SELECT
    }
    return table, {k: Selector(table, k).forecast() for k in PRIOR}


def actions(table, rolls, noise=STD):
    models = {k: Selector(table, k) for k in PRIOR}
    rows = []
    for name in sorted(cases()):
        model = models[name.split("-")[0]]
        for seed in SEEDS:
            error = Random(f"flat-v1/{name}/{seed}").gauss(0, 1)
            for policy in POLICIES:
                hits = []

                def observe(hits=hits, name=name, error=error):
                    hits.append(1)
                    return round(rolls[name]["mm"] + noise * error, 6)

                d = model.decide(policy, observe)
                require(len(hits) == int(d["read_mm"] is not None), "unexpected diagnostic call")
                rows.append({"cell": name, "seed": seed, "arm": policy, **d})
    return rows


def compute(record):
    require(record["conditions"] == cases(), "new or missing cell")
    with TemporaryDirectory() as tmp:
        files, _ = programs(Path(tmp), saved=record["qualification"])
        hashes = {k: sha(v) for k, v in files.items()}
    require(hashes == record["programs"], "program lookup drift")
    old = source()["screen"]
    for k, v in NAMES.items():
        require(record["training_runs"][k] == old[v], "different development outcomes")
    require(set(record["diagnostic"]) == set(SELECT) | set(cases()), "wrong approach table")
    for key, scenes, data in (
        ("training_runs", SELECT, record["training_runs"]),
        ("test_runs", cases(), record["test_runs"]),
    ):
        require(
            data.keys() == hashes.keys() and all(set(v) == scenes.keys() for v in data.values()),
            "unbalanced data",
        )
        for program, runs in data.items():
            for name, r in runs.items():
                require(
                    r["program"] == NAMES.get(program, program)
                    and r["condition"] == name
                    and r["contained"] == accepted(r)
                    and r["design_sha256"] == hashes[program],
                    "wrong simulation record",
                )
    roll = record["diagnostic"]
    table, forecast = train(record["training_runs"], {k: roll[k] for k in SELECT})
    actual = actions(table, roll)
    require(record["freeze"] == digest([table, forecast, actual]), "decision did not reproduce")
    by = {s: summary(actions(table, roll, s), record["test_runs"]) for s in (0.0, 3.0, 6.0)}
    scored = score(actual, record["test_runs"])
    main = summarized(scored)
    clusters = defaultdict(list)
    for r in scored:
        clusters[r["cell"]].append(r)
    # Precompute paired totals for each cell. Resample the operating cell, not sensor noise.
    delta = {}
    for name, block in clusters.items():
        totals = defaultdict(Counter)
        for row in block:
            for k in ("success", "cost", "tests", "waste", "utility"):
                totals[row["arm"]][k] += row[k]
        delta[name] = {
            arm + "/" + key: (totals["value"][key] - totals[arm][key]) / len(SEEDS)
            for arm in ("fixed", "blind", "always")
            for key in totals["value"]
        }
    draws = defaultdict(list)
    for sample in resample(sorted(delta)):
        for key in delta[sample[0]]:
            draws[key].append(mean(delta[c][key] for c in sample))
    return {
        "training": table,
        "forecast": forecast,
        "main": main,
        "noise_mm": {str(k): v for k, v in by.items()},
        "by_regime": {k: summarized([r for r in scored if r["cell"].startswith(k + "-")]) for k in PRIOR},
        "value_minus_other": intervals(draws),
        "episodes": scored,
        "record": digest(record),
    }


def score(picks, worlds):
    rows = []
    for pick in picks:
        r = worlds[pick["program"]][pick["cell"]]
        cleared_result = cleared(r)
        paid = int(pick["read_mm"] is not None)
        win = int(cleared_result["success"])
        price = round(1.0 + FEE * paid, 6)
        rows.append(
            {
                **pick,
                "reading": paid,
                "tests": 1 + paid,
                "cost": price,
                "success": win,
                "waste": 1 - win,
                "crossed": r["crossed"],
                "supported": r["contained"],
                "margin_mm": cleared_result["margin_mm"],
                "utility": round(REWARD * win - price, 6),
            }
        )
    return rows


def summarized(rows):
    out = {}
    for policy in POLICIES:
        seen = [r for r in rows if r["arm"] == policy]
        total = Counter()
        for k in ("success", "crossed", "supported", "waste", "reading", "tests", "utility", "cost"):
            total[k] = round(sum(r[k] for r in seen), 6)
        n = len(seen)
        out[policy] = {
            "n": n,
            **total,
            "programs": dict(Counter(r["program"] for r in seen)),
            "tests_per_success": proportion(total["tests"], total["success"]),
            "cost_per_success": proportion(total["cost"], total["success"]),
        }
    return out


def summary(rows, worlds):
    return summarized(score(rows, worlds))


def build(folder, workers=2):
    require(not folder.exists() and 1 <= workers <= 4, "choose an unused output path and 1–4 workers")
    require(
        not any(
            k in os.environ
            for k in ("RB_SETTLE_S", "CSIM_PARAMS", "RB_START_DY", "RB_SETTLE_DELTA", "RB_SUPPLY_SCALE")
        ),
        "unexpected parameter override",
    )
    designs, check = programs(folder / "input")
    hashes = {a: sha(p) for a, p in designs.items()}
    print("PROGRAMS", hashes, flush=True)
    dev = {k: source()["screen"][v] for k, v in NAMES.items()}
    hold = cases()

    def probes(pool, params):
        tasks = [(k, v, designs["d0"], hashes["d0"]) for k, v in params.items()]
        return dict(pool.map(diagnostic, tasks))

    def batch(pool, keys, params):
        table = {k: {} for k in keys}
        tasks = [(NAMES.get(k, k), s, designs[k], hashes[k], params[s]) for k in keys for s in params]
        for t, r in zip(tasks, pool.map(simulate_one, tasks), strict=True):
            k = next(w for w in keys if NAMES.get(w, w) == t[0])
            table[k][r["condition"]] = r
            print("ROLLOUT", k, r["condition"], r["crossed"], r["contained"], flush=True)
        return table

    with ProcessPoolExecutor(max_workers=workers) as pool:
        if "early" in designs:
            dev.update(batch(pool, ["early"], SELECT))
        old = probes(pool, SELECT)
        table, forecast = train(dev, old)
        sensed = probes(pool, hold)
        chosen = actions(table, sensed)
        frozen = digest([table, forecast, chosen])
        save(folder / "decisions.json", {"forecast": forecast, "table": table, "decisions": chosen})
        print("ACTION_FREEZE", frozen, flush=True)
        runs = batch(pool, list(designs), hold)
    result = {
        "training_runs": dev,
        "diagnostic": {**old, **sensed},
        "freeze": frozen,
        "test_runs": runs,
        "conditions": hold,
        "programs": hashes,
        "qualification": check,
    }
    save(folder / "record.json", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--simulate", action="store_true")
    p.add_argument("--out", type=Path, default=ROOT / "out/preflight")
    p.add_argument("--workers", type=int, default=2)
    args = p.parse_args()
    data = build(args.out, args.workers) if args.simulate else read(STUDY / "harness/preflight.json")
    result = compute(data)
    save(args.out / "report.json", result)
    print("PREFLIGHT", result["record"], result["forecast"], result["main"], flush=True)
    if not args.simulate and (STUDY / "harness/value.json").is_file():
        require(result == read(STUDY / "harness/value.json"), "different value-of-information replay")
