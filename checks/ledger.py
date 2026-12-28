"""Recount the paired studies from submission bytes, hidden outcomes and metered calls.

Deliberately independent of the policy and its summary functions. Assembly identity
comes from placed inventory and joints, so changing a timing token is not a rebuild.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from math import isclose
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.io import ROOT, STUDY, digest, read, require, save
from forge.evidence import records


def equal(a, b):
    return isclose(a, b, rel_tol=0, abs_tol=1e-7)


def hardware_map():
    from forge.coder import library

    with tempfile.TemporaryDirectory() as tmp:
        codes, verdict = library(Path(tmp))
        identities = {}
        for key in codes.values():
            d = read(Path(tmp) / key / "design.json")
            identities[key] = digest(
                {
                    k: d.get(k, [])
                    for k in ("parts", "connections", "gear_meshes", "chains", "chassis", "motor", "battery")
                }
            )
    require(len({identities[k] for k, v in verdict.items() if v["passed"]}) == 2, "different chassis set")
    return identities, {k for k, v in verdict.items() if v["passed"]}


def meter(rows, cache, charge):
    seen = set()
    counts = defaultdict(Counter)
    groups = defaultdict(dict)
    first = defaultdict(set)
    orders = defaultdict(set)
    identities = defaultdict(set)
    samples = defaultdict(set)
    for row in rows["episodes"]:
        key = (row["bench"], row["level"], row["seed"])
        arm = row["arm"]
        ids = row["model_calls"]
        require(
            arm not in groups[key] and ids and len(ids) <= 4 and 0 <= row["requests"] <= 1,
            "ambiguous episode or code budget",
        )
        first[key].add(ids[0])
        orders[key].add(tuple(row["menu"]))
        identities[key].add(row["tries"][0])
        samples[key[:2]].add(key[-1])
        seen.update(ids)
        require(
            all(
                cache[h]["seed"] == key[2] + 101 * i
                and cache[h]["eval_runs"] <= 96
                and cache[h]["prompt_tokens"] <= 672
                for i, h in enumerate(ids)
            ),
            "inference budget",
        )
        counts[arm].update(
            inferences=len(ids),
            episodes=1,
            prompt_tokens=sum(cache[h]["prompt_tokens"] for h in ids),
            evaluation_runs=sum(cache[h]["eval_runs"] for h in ids),
        )
        selected = row["tries"]
        require(
            0 < len(selected) <= 2
            and len(selected) == len(set(selected))
            and set(selected) <= set(row["menu"]),
            "invalid program sequence",
        )
        sequence, cost = charge(row, counts[arm])
        require(equal(row["cost"], cost) and not any(sequence[:-1]), "cost or stopping drift")
        success = int(sequence[-1])
        require(success == row["success"], "mismatched observed outcome")
        counts[arm].update(
            successes=success,
            total_cost=cost,
            failed_builds=len(selected) - success,
            experiments=len(selected),
            requests=row["requests"],
        )
        groups[key][arm] = row
    require(
        all(len(v) == 1 for g in (first, orders, identities) for v in g.values()),
        "different starting resources",
    )
    require(all(seeds == {117, 283, 419, 631, 809} for seeds in samples.values()), "different seeds")
    for group in groups.values():
        require(set(group) == set(rows["summary"]), "dropped arm")
    for arm, values in counts.items():
        expected = rows["summary"][arm]
        for k, n in values.items():
            if k in ("impossible_rebuilds", "unnecessary_readings", "possible_later", "first_wins"):
                continue
            require(equal(n, expected[k]), "wrong total for " + arm + "/" + k)
        # Independently check denominators. False simulated passes are failed attempts,
        # while fabricated chassis can survive a reprogramming.
        for field, top, bottom in (
            ("experiments_per_success", "experiments", "successes"),
            ("cost_per_success", "total_cost", "successes"),
            ("false_pass_rate", "failed_builds", "experiments"),
            ("task_success", "successes", "episodes"),
        ):
            require(equal(expected[field], values[top] / values[bottom]), "wrong denominator for " + field)
    return {"paired_assignments": len(groups), "unique_calls": len(seen), "counts": counts}


def recorded():
    cat = records()
    table = read(STUDY / "trials/index.json")
    files = {v["path"]: v for v in table["trials"] if v["use"] == "benchmark" and v["recorded_try"] == 0}
    bindings = read(STUDY / "trials/report.json")["initial"]
    saved = read(STUDY / "archive-coder/report.json")
    cache = read(STUDY / "archive-coder/completions.json")

    def charge(r, c):
        require(len(r["model_calls"]) + r["requests"] <= 2, "more than two retrieval slots")
        require(
            len({digest([cat[k]["rules"], cat[k]["path"].endswith("/print.json")]) for k in r["menu"]}) == 1,
            "mixed fabrication rules",
        )
        choices = dict(zip([f"run({x})" for x in "ABCD"], r["menu"]))
        sequence = []
        price = 0.2 * r["requests"]
        for i, k in enumerate(r["tries"]):
            require(choices[cache[r["model_calls"][i]]["source"]] == k, "wrong call expansion")
            data = cat[k]
            require(
                (data["bench"], data["level"]) == (r["bench"], r["level"]) and data["split"] == "reserved",
                "wrong assigned task",
            )
            record = files[bindings[k]["path"]]
            require(record["label"] in ("pass", "fail") and record["identity"], "missing original trial")
            sequence.append(record["label"] == "pass")
            price += 1 + data["pieces"] / 200 + 0.5 * data["printed"]
        require(price <= 7.0, "price ceiling")
        c.update(first_wins=int(sequence[0]))
        return sequence, price

    result = {k: meter(v, cache, charge) for k, v in saved.items()}
    require(
        {h for study in saved.values() for e in study["episodes"] for h in e["model_calls"]} == set(cache),
        "orphaned retrieval source",
    )
    return result


def virtual(report, oracle, cache, identities, accepted):
    def charge(r, c):
        slot = f"{r['bench']}/{r['seed']}"
        world = oracle[slot]
        require(set(world) == accepted, "official candidate coverage")
        require(
            len(r["official_checks"]) <= 4 and r["tries"] == [k for k in r["official_checks"] if k in world],
            "official gate bypass",
        )
        seq = [world[k]["passed"] for k in r["tries"]]
        chassis = len({identities[k] for k in r["tries"]})
        reachable = any(y["passed"] for y in world.values())
        require(r["chassis"] == chassis and r["wasted_chassis"] == chassis - int(any(seq)), "rebuilt program")
        c.update(
            first_wins=int(seq[0]),
            new_chassis=chassis,
            wasted_chassis=chassis - int(any(seq)),
            impossible_rebuilds=int(not reachable and chassis > 1),
            unnecessary_readings=int(not reachable and r["requests"] > 0),
            possible_later=int(reachable and not any(seq)),
        )
        cost = 0.8 * chassis + 0.2 * len(seq) + 0.1 * r["requests"]
        require(cost <= 2.30 + 1e-7 and equal(r["utility"], 5 * int(any(seq)) - cost), "inconsistent utility")
        return seq, cost

    metrics = meter(report, cache, charge)
    require(metrics["paired_assignments"] == len(oracle), "dropped worlds")
    return metrics


def audit():
    layouts, accepted = hardware_map()
    result = {"archive": recorded()}
    linux = read(STUDY / "linux/completions.json")
    for platform in ("mac", "linux"):
        for name in ("coder", "rescue"):
            p = (STUDY / name / "report.json") if platform == "mac" else STUDY / "linux" / (name + ".json")
            if not p.exists():
                require(platform == "mac" and name == "rescue", "missing primary")
                continue
            cache = read(STUDY / name / "completions.json") if platform == "mac" else linux
            result[platform + "/" + name] = virtual(
                read(p), read(STUDY / name / "oracle.json"), cache, layouts, accepted
            )
    pool = dict(linux)
    for name in ("spatial", "spatial/refined", "agreement"):
        directory = STUDY / name
        more = read(directory / "additional.json")
        require(not set(more) & pool.keys(), "duplicate cached response")
        pool.update(more)
        result[name] = virtual(
            read(directory / "report.json"), read(directory / "oracle.json"), pool, layouts, accepted
        )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "out/independent.json")
    args = p.parse_args()
    result = audit()
    save(args.out, result)
    print(
        "Recounted",
        sum(r["paired_assignments"] for k, r in result.items() if k != "archive"),
        "virtual assignments and",
        sum(r["paired_assignments"] for r in result["archive"].values()),
        "archive assignments. Overlapping cohorts are not pooled.",
    )
