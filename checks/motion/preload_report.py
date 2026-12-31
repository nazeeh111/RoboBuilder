"""Recheck preloaded decisions from optical samples and score only after the motor files agree."""

from __future__ import annotations

import argparse
import csv
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np

from checks.motion import beam_record
from checks.motion import preload_test as experiment
from checks.motion.passage_report import contrast, counts, table
from checks.motion.preload_gate import AXLES, BASE, GATE, SLOTS, verify
from checks.motion.preload_test import (
    ARMS,
    FIRST,
    RETRY,
    belongs,
    choices,
    freeze,
    inputs,
    jobs,
    menus,
    plan,
    unpack,
)
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.repair.chassis import HERE

FILES = {"first": FIRST, "retry": RETRY}
CENTRES = HERE / "preload-centres"


def margin(row, item, witness):
    """A stricter diagnostic. Check the entire last second, not the last pose alone."""
    if not row["held"]:
        return False
    token = row["poses"]
    _, p = beam_record.unpack(witness[token], token)
    q = p[-101:] * 1000
    x = q[:, :, 0] - item["crest_mm"]
    y = np.abs(q[:, :, 1])
    z = np.abs(q[:, :, 2] - item["height_mm"] - 31.32)
    return bool(x.min() >= 31.32 and x.max() <= 352 - 31.32 and y.max() <= 152 - 31.32 and z.max() <= 1.6)


def verify_trial(item, row, stage, action, ids, witness, used):
    # B88 names identify the same two L motor instances, used only to audit both actual receipts.
    require(
        beam_record.normalize(row, {**item, "frame": "B88"}, witness, used) == row, "unexpected correction"
    )
    name = item["frame"]
    mode = "first" if stage == "first" else action if isinstance(action, str) else "fixed"
    times = menus()[name]
    ms = row["ms"]
    require(
        type(ms) is int and ms in times and row["design_sha256"] == ids[name + "/" + str(ms)],
        "unverified program",
    )
    require(row["initial_ms"] == (action if mode == "fixed" else BASE), "preloaded a different stop")
    if mode == "fixed":
        require(ms == action and row["change_s"] is None and row["sensor"] is None, "changed a fixed retry")
        return None
    e, series, loc = unpack(row["sensor"], inputs(item, stage, mode))
    if mode == "first":
        require(ms == BASE and row["actions"] == choices(times, e), "adapted the first run or drifted choice")
    else:
        require(ms == e["ms"], "unobserved schedule")
    if mode != "first" and ms < BASE:
        t = row["change_s"]
        require(
            e["crossed"]
            and e["windows"] == e["events"]
            and e["latest"] == e["frame"]
            and (e["frame"] + 1) * 125 <= ms
            and abs(t - e["frame"] * 0.125) < 0.001
            and t + 0.124 <= ms / 1000,
            "late or incomplete trigger",
        )
    else:
        require(row["change_s"] is None, "unexpected edit")
    return series, loc


def audit(stage, data, path=CENTRES):
    items = plan()
    if stage == "retry":
        prior = read(FIRST)
        require(prior["lock"] == freeze() and data["first_sha256"] == sha(FIRST), "changed first actions")
        items = {k: v for k, v in items.items() if not prior["runs"][k]["held"]}
    ids = verify(read(GATE), full=False)
    require(
        data["lock"] == freeze() and ids == data["programs"] and items.keys() == data["runs"].keys(),
        "different cases",
    )
    require(set(data["shards"]) == set(map(str, jobs(stage))), "missing shard")
    meta = {k: v for k, v in data.items() if k not in ("runs", "shards")}
    extra = {}
    for job in jobs(stage):
        rows = {}
        file = path / f"{stage}-{job}.json"
        witness = read(file)
        used = set()
        for k, item in items.items():
            if not belongs(stage, job, item):
                continue
            row = rows[k] = data["runs"][k]
            if stage == "first":
                verify_trial(item, row, stage, BASE, ids, witness, used)
                extra[k] = margin(row, item, witness)
            else:
                require(set(row) == set(ARMS), "missing control")
                source = prior["runs"][k]["actions"]
                extra[k] = {}
                camera = {}
                cache = {}
                for a, v in row.items():
                    action = source[a]
                    require(cache.setdefault(action, v) == v, "changed reuse")
                    t = verify_trial(item, v, stage, action, ids, witness, used)
                    if t is not None:
                        camera[a] = t
                    extra[k][a] = margin(v, item, witness)
                # Compare the RGB-derived luma common to both real-time prefixes
                # before either has committed a decision. No future frame is needed.
                x, small = camera["live"]
                y, large = camera["guard"]
                indices = [large.index(j) for j in small]
                for f in range(min(len(x), len(y))):
                    require(
                        x[f] == bytes(y[f][i] for i in indices), "different optical inputs before actuation"
                    )
        require(used == witness.keys(), "unknown support window")
        require(
            data["shards"][str(job)] == {"poses": sha(file), "runs": digest({**meta, "runs": rows})},
            "incorrect shard",
        )
    return extra


def merge(stage, folder):
    if stage == "retry":
        audit("first", read(FIRST))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        data = None
        for job in jobs(stage):
            page = folder / f"preload-{stage}-{job}.json"
            trace = folder / f"support-{stage}-{job}.json"
            body = read(page)
            rows = body.pop("runs")
            if data is None:
                data = {**body, "runs": {}, "shards": {}}
            require(
                body == {k: v for k, v in data.items() if k not in ("runs", "shards")}
                and rows.keys().isdisjoint(data["runs"]),
                "mixed or duplicate experiment",
            )
            data["runs"].update(rows)
            data["shards"][str(job)] = {"poses": sha(trace), "runs": sha(page)}
            beam_record.deposit(root / f"{stage}-{job}.json", trace.read_bytes())
        records = audit(stage, data, root)
        for p in root.iterdir():
            beam_record.deposit(CENTRES / p.name, p.read_bytes())
    beam_record.deposit(FILES[stage], encode(data) + b"\n")
    print("VERIFIED", stage, len(records), sha(FILES[stage]))
    if stage == "first":
        print("Initial failures", sum(not r["held"] for r in data["runs"].values()))


def report(folder):
    first, retry = read(FIRST), read(RETRY)
    before = audit("first", first)
    after = audit("retry", retry)
    starts, runs = first["runs"], retry["runs"]
    items = plan()
    effects = {a: table(starts, runs, a, "original") for a in ARMS}
    for a, stats in effects.items():
        for k, s in stats.items():
            require(s["new_builds"] == s["extra_cameras"] == 0, "unsupported intervention")
            cost = int(k in runs and a in ("live", "guard"))
            s["extra_cameras"] = cost
            s["charged"] += cost
            s["extra_margin"] = int(after[k][a] if k in runs else before[k])
            s["rescue_extra_margin"] = int(k in runs and after[k][a])
            s["retained"] = int(k in runs and runs[k][a]["ms"] == BASE)
            s["earlier"] = int(k in runs and runs[k][a]["ms"] < BASE)
            s["retained_rescued"] = int(s["retained"] and s["rescued"])

    def summary(keys):
        return {a: counts(effects[a], starts, runs, a, keys) for a in ARMS}

    comparisons = [
        contrast(effects, ("guard", a), items, "preload")
        for a in ("direct", "repeat", "early", "first", "live")
    ]
    duplicates = []
    for k, group in runs.items():
        for a in ("live", "guard"):
            for b in ("repeat", "early", "first", "direct", "live"):
                if a == b:
                    continue
                left, right = group[a], group[b]
                if left["ms"] == right["ms"]:
                    duplicates.append(
                        {
                            q: left.get(q) == right.get(q)
                            for q in ("held", "poses", "crossed", "brakes", "window")
                        }
                    )
    screen = read(GATE)
    actions = sum(len(set(starts[k]["actions"].values())) for k in runs)
    distinct = sum(len({r["ms"] for r in g.values()}) for g in runs.values())
    results = {
        "scope": "Simulated preloaded program on two related L drives. No physical action.",
        "physical_trials": 0,
        "physical_pass": None,
        "first": sha(FIRST),
        "retry": sha(RETRY),
        "settings": len({k.rsplit("/", 1)[0] for k in items}),
        "settings_with_failures": len({k.rsplit("/", 1)[0] for k in runs}),
        "reserved": len(experiment.settings()),
        "admitted": len(starts),
        "reference_schedules": len(SLOTS) * len(AXLES),
        "upstream_crossing_runs": sum(
            1 + len(r["judge"]["nudges"]) for v in screen.values() for r in v.values()
        ),
        "reference_stops": sum(len(r["stops"]) for v in screen.values() for r in v.values()),
        "trial_executions": len(starts) + actions,
        "distinct_case_programs": len(starts) + distinct,
        "eligible": {k: list(v) for k, v in menus().items()},
        "repeated_program_pairs": len(duplicates),
        "matching_pairs": {
            q: sum(x[q] for x in duplicates) for q in ("held", "poses", "crossed", "brakes", "window")
        },
        "totals": summary(list(items)),
        "contrasts": comparisons,
        "by_frame": {f: summary([k for k, v in items.items() if v["frame"] == f]) for f in AXLES},
        "by_angle": {
            str(a): summary([k for k, v in items.items() if v["angle"] == a])
            for a in sorted({v["angle"] for v in items.values()})
        },
        "camera": {
            a: dict(Counter(row[a]["sensor"]["event"]["reason"] for row in runs.values()))
            for a in ("live", "guard")
        },
        "changed_timing": [k for k, v in runs.items() if v["guard"]["ms"] != v["live"]["ms"]],
    }
    save(folder / "preload-results.json", results)
    with (folder / "preload.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "case",
                "arm",
                "first_hold",
                "retry",
                "ms",
                "camera",
                "observed_frame",
                "windows",
                "events",
                "reason",
                "change_s",
                "brake_s",
                "crossed",
                "diverged",
                "failure",
                "rescued",
                "held",
                "extra_margin",
                "unsuccessful",
                "paid_tenths",
                "design_sha256",
                "poses_sha256",
            ]
        )
        for k, v in starts.items():
            for a in ARMS:
                s = effects[a][k]
                r = runs[k][a] if k in runs else v
                e = r["sensor"]["event"] if r["sensor"] else {}
                w.writerow(
                    [
                        k,
                        a,
                        s["first_pass"],
                        s["retry"],
                        r["ms"],
                        s["extra_cameras"],
                        *[e.get(q) for q in ("frame", "windows", "events", "reason")],
                        r["change_s"],
                        max(r["brakes"].values(), default=None),
                        r["crossed"],
                        r["diverged"],
                        r["failure"],
                        s["rescued"],
                        s["success"],
                        s["extra_margin"],
                        s["unsuccessful"],
                        s["charged"],
                        r["design_sha256"],
                        r.get("poses"),
                    ]
                )
    print(
        "PRELOADED",
        digest(results),
        [(a, v["rescued"], v["unsuccessful"]) for a, v in results["totals"].items()],
    )
    print("PRIMARY", comparisons[0])
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", choices=FILES)
    p.add_argument("--shards", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/preload-report")
    a = p.parse_args()
    if a.merge:
        require(a.shards, "supply --shards")
        merge(a.merge, a.shards)
    else:
        report(a.out)
