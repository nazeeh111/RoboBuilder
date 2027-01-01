"""Check the hidden trial outputs only after the corresponding observations and choices are fixed."""

from __future__ import annotations

import argparse
import csv
import tempfile
from itertools import combinations
from pathlib import Path

from checks.motion import beam_record
from checks.motion.approach_gate import BASE, FRAMES, GATE, TIMES, menu, passes, verify
from checks.motion.approach_test import (
    ANGLES,
    ARMS,
    FIRST,
    LIVE,
    RETRY,
    belongs,
    freeze,
    inputs,
    jobs,
    plan,
    settings,
    unpack,
)
from checks.motion.passage_report import contrast, counts, table
from checks.motion.preload_report import margin
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.repair.approach import attempts, request
from forge.repair.chassis import HERE

FILES = {"first": FIRST, "retry": RETRY}
CENTRES = HERE / "approach-centres"


def observation(item, row, stage, action, times, ids):
    first = stage == "first"
    active = action in LIVE
    ms = row["ms"]
    require(
        type(ms) is int and ms in TIMES and row["design_sha256"] == ids[f"{item['frame']}/{ms}"],
        "different hardware or schedule",
    )
    require(row["initial_ms"] == (BASE if active else action), "changed initial time")
    if first or active:
        e, _, _ = unpack(row["sensor"], inputs(item, stage, times))
        if first:
            require(row["actions"] == attempts(e, times), "different first decisions")
        else:
            require(e["ms"] == request(e, times), "different stock decision")
    else:
        require(row["sensor"] is None, "unexpected observation")
    expected = request(e, times, early=action == "conditional") if active else action
    require(ms == expected, "different actual request")
    if active and ms < BASE:
        t = row["change_s"]
        require(
            e["crossed"]
            and e["windows"] == e["events"]
            and e["latest"] == e["frame"]
            and (e["frame"] + 1) * 125 <= ms
            and abs(t - e["frame"] / 8) < 0.001
            and t + 0.124 <= ms / 1000,
            "insufficient lead or a missed trigger",
        )
    else:
        require(row["change_s"] is None, "unexpected digital intervention")


def audit(stage, data, path=CENTRES):
    gate = read(GATE)
    items = plan(gate)
    ids = verify(gate)
    meta = {"lock": freeze(gate), "programs": ids}
    if stage == "retry":
        prior = read(FIRST)
        require(prior["lock"] == meta["lock"], "changed choices")
        meta["first_sha256"] = sha(FIRST)
        items = {k: v for k, v in items.items() if not prior["runs"][k]["held"]}
    require(
        meta == {k: v for k, v in data.items() if k not in ("runs", "shards")}
        and items.keys() == data["runs"].keys(),
        "different inputs or incomplete acquisition",
    )
    require(set(data["shards"]) == set(map(str, jobs(stage))), "missing jobs")
    extra = {}
    for job in jobs(stage):
        file = path / f"{stage}-{job}.json"
        traces = read(file)
        rows = {}
        used = set()
        for key, item in items.items():
            if not belongs(stage, job, item):
                continue
            rows[key] = row = data["runs"][key]
            times = menu(gate, item["frame"])
            group = {"first": row} if stage == "first" else row
            actions = {"first": BASE} if stage == "first" else prior["runs"][key]["actions"]
            require(group.keys() == actions.keys(), "incomplete arms")
            if stage == "retry":
                require(set(group) == set(ARMS), "wrong retry set")
                require(
                    group["stock"]["sensor"] == group["conditional"]["sensor"],
                    "different optical samples or sampling horizon before the edit",
                )
            cache = {}
            extra[key] = {}
            for arm, v in group.items():
                action = actions[arm]
                require(cache.setdefault(action, v) == v, "changed reuse")
                observation(item, v, stage, action, times, ids)
                # The two drive names and wheel names are those of the B88 template.
                require(
                    beam_record.normalize(v, {**item, "frame": "B88"}, traces, used) == v,
                    "unexpected clock correction",
                )
                extra[key][arm] = margin(v, item, traces)
        require(used == traces.keys(), "unmatched wheel data")
        require(
            data["shards"][str(job)] == {"poses": sha(file), "runs": digest({**meta, "runs": rows})},
            "different job bytes",
        )
    return extra


def merge(stage, folder):
    if stage == "retry":
        audit("first", read(FIRST))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        data = None
        for job in jobs(stage):
            page = folder / f"approach-{stage}-{job}.json"
            trace = folder / f"centre-{stage}-{job}.json"
            body = read(page)
            rows = body.pop("runs")
            if data is None:
                data = {**body, "runs": {}, "shards": {}}
            require(
                body == {k: v for k, v in data.items() if k not in ("runs", "shards")}
                and rows.keys().isdisjoint(data["runs"]),
                "mixed inputs",
            )
            data["runs"].update(rows)
            data["shards"][str(job)] = {"poses": sha(trace), "runs": sha(page)}
            beam_record.deposit(root / f"{stage}-{job}.json", trace.read_bytes())
        extra = audit(stage, data, root)
        for p in root.iterdir():
            beam_record.deposit(CENTRES / p.name, p.read_bytes())
    beam_record.deposit(FILES[stage], encode(data) + b"\n")
    print("VERIFIED", stage, len(extra), sha(FILES[stage]))
    if stage == "first":
        print("Initial failures", sum(not r["held"] for r in data["runs"].values()))


def report(folder):
    gate, first, retry = map(read, (GATE, FIRST, RETRY))
    before, after = audit("first", first), audit("retry", retry)
    starts, runs = first["runs"], retry["runs"]
    items = plan(gate)
    effects = {a: table(starts, runs, a, "original") for a in ARMS}
    records = []
    for a, stats in effects.items():
        for k, s in stats.items():
            required = k in runs
            attempt = runs[k][a] if required else starts[k]
            e = (attempt["sensor"] or {}).get("event", {})
            stock = passes(gate[items[k]["frame"]][str(attempt["ms"])])
            strict = after[k][a] if required else before[k]["first"]
            require(
                s["new_builds"] == s["extra_cameras"] == 0 and s["success"] == int(attempt["held"]),
                "unsupported action or different credit",
            )
            s["extra_cameras"] = int(required and a in LIVE)
            s["charged"] += s["extra_cameras"]
            require(s["charged"] <= 13, "exceeded common budget")
            s["extra_margin"] = int(strict)
            s["rescue_extra_margin"] = int(required and strict)
            s["ineligible"] = int(not stock)
            s["eligible_rescues"] = int(s["rescued"] and stock)
            s["eligible_holds"] = int(attempt["held"] and stock)
            s["changed_branch"] = int(
                required and a == "conditional" and attempt["ms"] != runs[k]["stock"]["ms"]
            )
            if a not in ("fixed", "conditional"):
                require(stock, "a stock policy used an ineligible program")
            records.append(
                [
                    k,
                    a,
                    int(starts[k]["held"]),
                    int(required),
                    starts[k]["sensor"]["event"]["frame"],
                    e.get("frame") if required else None,
                    e.get("reason") if required else None,
                    attempt["initial_ms"],
                    attempt["ms"],
                    attempt["change_s"],
                    attempt["brakes"].get("motor_f"),
                    attempt["brakes"].get("motor_r"),
                    int(stock),
                    int(attempt["crossed"]),
                    int(attempt["diverged"]),
                    attempt["failure"],
                    s["rescued"],
                    s["success"],
                    int(strict),
                    s["charged"],
                    attempt["design_sha256"],
                    attempt.get("poses"),
                ]
            )

    def summary(keys):
        return {a: counts(effects[a], starts, runs, a, keys) for a in ARMS}

    common = 0
    mismatches = []
    for key, group in runs.items():
        for a, b in combinations(ARMS, 2):
            left, right = group[a], group[b]
            if left["ms"] != right["ms"] or starts[key]["actions"][a] == starts[key]["actions"][b]:
                continue
            common += 1
            changed = [
                k
                for k in (
                    "design_sha256",
                    "brakes",
                    "goal_s",
                    "crossed",
                    "diverged",
                    "held",
                    "window",
                    "poses",
                )
                if left.get(k) != right.get(k)
            ]
            if changed:
                mismatches.append([key, a, b, changed])
    compare = [
        contrast(effects, ("conditional", a), items, "approach")
        for a in ("stock", "direct", "repeat", "fixed")
    ]
    results = {
        "scope": "Simulation only. Earlier conditional and fixed programs can be ineligible for stock.",
        "physical_pass": None,
        "physical_trials": 0,
        "first": sha(FIRST),
        "retry": sha(RETRY),
        "reserved": len(settings()),
        "admitted": len(starts),
        "failures": len(runs),
        "settings": len({k.rsplit("/", 1)[0] for k in items}),
        "failure_settings": len({k.rsplit("/", 1)[0] for k in runs}),
        "stock_files": len(FRAMES) * len(TIMES),
        "stock_crossing_runs": sum(
            1 + len(r["judge"]["nudges"]) for rows in gate.values() for r in rows.values()
        ),
        "stock_hold_runs": sum(len(r["stops"]) for rows in gate.values() for r in rows.values()),
        "executions": len(starts) + sum(len(set(starts[k]["actions"].values())) for k in runs),
        "distinct_program_cases": len(starts)
        + sum(len({r["ms"] for r in g.values()}) for g in runs.values()),
        "matched_pairs": common,
        "differences": mismatches,
        "totals": summary(list(items)),
        "frames": {
            f: summary([k for k, d in items.items() if d["frame"] == f])
            for f in first["lock"]["times"]
            if BASE in first["lock"]["times"][f]
        },
        "angles": {str(t): summary([k for k, d in items.items() if d["angle"] == t / 10]) for t in ANGLES},
        "comparisons": compare,
    }
    save(folder / "approach-results.json", results)
    with (folder / "approach.csv").open("w", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(
            [
                "case",
                "arm",
                "first_hold",
                "retry",
                "first_frame",
                "retry_frame",
                "retry_observation",
                "initial_ms",
                "requested_ms",
                "change_s",
                "front_brake_s",
                "rear_brake_s",
                "stock_pass",
                "crossed",
                "diverged",
                "failure",
                "rescued",
                "held",
                "extra_margin",
                "paid_tenths",
                "design_sha256",
                "poses_sha256",
            ]
        )
        w.writerows(records)
    print(
        "APPROACH",
        digest(results),
        [(a, s["rescued"], s["eligible_rescues"], s["extra_margin"]) for a, s in results["totals"].items()],
    )
    print("PRIMARY", compare[0], "MATCHED", common, "DIFFERENCES", len(mismatches))
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", choices=FILES)
    p.add_argument("--shards", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/approach-report")
    args = p.parse_args()
    if args.merge:
        require(args.shards is not None, "name the acquisition folder")
        merge(args.merge, args.shards)
    if args.merge != "first":
        report(args.out)
