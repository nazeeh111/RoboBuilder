"""Audit the priced measurement. All reported outcomes use a preselected wheel-size-aware endpoint."""

from __future__ import annotations

import argparse
import csv
import tempfile
from pathlib import Path

from checks.motion.beam_record import deposit
from checks.motion.height import held
from checks.motion.mount_record import verify
from checks.motion.passage_report import contrast, counts, table
from checks.motion.rise_test import (
    ARMS,
    FIRST,
    INITIAL,
    RETRY,
    batches,
    belongs,
    freeze,
    inventory_check,
    plan,
    policy,
)
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.repair.chassis import HERE

RECORDS = {"first": FIRST, "retry": RETRY}
POSES = HERE / "rise-centres"


def check_choice(row, item, command, ids, witnesses, used):
    r = dict(row)
    tight = r.pop("tight_hold")
    verify(r, item, command, ids, witnesses, used)
    require(tight is held(r, "tight"), "different preselected hold test")


def audit(stage, data, poses=POSES):
    items = plan()
    if stage == "retry":
        prior = read(FIRST)
        require(prior["lock"] == freeze() and data["first_sha256"] == sha(FIRST), "changed initial results")
        items = {k: v for k, v in items.items() if not prior["runs"][k]["tight_hold"]}
    with tempfile.TemporaryDirectory() as temp:
        ids = inventory_check(Path(temp), full=False)
    require(
        data["lock"] == freeze() and data["programs"] == ids and items.keys() == data["runs"].keys(),
        "different cases",
    )
    require(data["shards"].keys() == set(map(str, batches(stage))), "missing shards")
    base = {k: v for k, v in data.items() if k not in ("runs", "shards")}
    for job in batches(stage):
        path = poses / f"{stage}-{job}.json"
        witness = read(path)
        used = set()
        rows = {}
        for k, i in items.items():
            if not belongs(stage, job, i):
                continue
            rows[k] = row = data["runs"][k]
            if stage == "first":
                check_choice(row, i, INITIAL, ids, witness, used)
                e = policy(i["frame"], row["patches"], lambda i=i: i["ruler_mm"])
                require(e == {v: row[v] for v in ("actions", "receipt")}, "uncommitted response")
                receipt = row["receipt"]
                require(
                    receipt["read"] == (row["event"]["reason"] == "timeout")
                    and receipt["rise_mm"] == (i["ruler_mm"] if receipt["read"] else None),
                    "incorrect ruler use",
                )
            else:
                require(set(row) == set(ARMS), "missing method")
                cache = {}
                for arm, v in row.items():
                    a = prior["runs"][k]["actions"][arm]
                    check_choice(v, i, a, ids, witness, used)
                    require(cache.setdefault(a, v) == v, "reuse changed the outcome")
                for m in ("direct", "timing"):
                    if "omitted" in row[m]:
                        continue
                    left, right = row[m], row["repeat"]
                    n = min(
                        len(left["patches"]), len(right["patches"]), ((left["ms"] or 4050) + 124) // 125, 25
                    )
                    require(left["patches"][:n] == right["patches"][:n], "different restart imagery")
        require(witness.keys() == used, "unexplained positions")
        require(
            data["shards"][str(job)] == {"poses": sha(path), "runs": digest({**base, "runs": rows})},
            "altered ledger",
        )
    return len(items)


def merge(stage, folder):
    result = None
    if stage == "retry":
        audit("first", read(FIRST))
    with tempfile.TemporaryDirectory() as scratch:
        target = Path(scratch)
        for job in batches(stage):
            path = folder / f"rise-{stage}-{job}.json"
            blob = folder / f"height-{stage}-{job}.json"
            page = read(path)
            rows = page.pop("runs")
            if result is None:
                result = {**page, "runs": {}, "shards": {}}
            require(
                page == {k: v for k, v in result.items() if k not in ("runs", "shards")}
                and rows.keys().isdisjoint(result["runs"]),
                "wrong batch",
            )
            result["runs"].update(rows)
            result["shards"][str(job)] = {"poses": sha(blob), "runs": sha(path)}
            deposit(target / f"{stage}-{job}.json", blob.read_bytes())
        print(stage, audit(stage, result, target))
        for p in target.glob("*.json"):
            deposit(POSES / p.name, p.read_bytes())
    deposit(RECORDS[stage], encode(result) + b"\n")
    print("VERIFIED", sha(RECORDS[stage]))
    if stage == "first":
        print("First failures", sum(not r["tight_hold"] for r in result["runs"].values()))


def report(out):
    starts, retries = read(FIRST), read(RETRY)
    audit("first", starts)
    audit("retry", retries)
    items = plan()
    changes = [k for k, r in starts["runs"].items() if r["tight_hold"] != r["held"]]
    initial = {k: {**r, "held": r["tight_hold"]} for k, r in starts["runs"].items()}
    runs = retries["runs"]
    effects = {a: table(initial, runs, a, "tight") for a in ARMS}
    for a, rows in effects.items():
        for k, stats in rows.items():
            stats["rise_checks"] = int(a == "measure" and k in runs and initial[k]["receipt"]["read"])
            stats["charged"] += stats["rise_checks"]

    def summary(keys):
        results = {a: counts(effects[a], initial, runs, a, keys) for a in ARMS}
        for a, t in results.items():
            t["cost_with_free_ruler"] = round((t["charged"] - t["rise_checks"]) / 10, 1)
            t["absolute_holds_same_starts"] = sum(
                int(starts["runs"][k]["held"] if k not in runs else runs[k][a]["held"]) for k in keys
            )
        return results

    comparisons = [
        contrast(effects, ("measure", a), items, "rise")
        for a in ("timeout", "direct", "timing", "repeat", "wheels")
    ]
    result = {
        "scope": "Simulation only. New settings on known M drives. Tight radius-relative final heights.",
        "physical_trials": 0,
        "physical_success": None,
        "first": sha(FIRST),
        "retry": sha(RETRY),
        "changed_first_credit": changes,
        "settings": len({k.rsplit("/", 1)[0] for k in items}),
        "settings_with_failures": len({k.rsplit("/", 1)[0] for k in runs}),
        "totals": summary(list(items)),
        "contrasts": comparisons,
        "frame": {n: summary([k for k, v in items.items() if v["frame"] == n]) for n in ("D112", "SF104")},
        "angle": {
            str(n): summary([k for k, v in items.items() if v["angle"] == n])
            for n in sorted({v["angle"] for v in items.values()})
        },
    }
    save(out / "rise-results.json", result)
    with (out / "rise.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "case",
                "arm",
                "event",
                "rise_mm",
                "ruler",
                "first_hold",
                "retry",
                "action",
                "small",
                "ms",
                "camera",
                "new_build",
                "wasted",
                "paid_tenths",
                "crossed",
                "diverged",
                "failure",
                "rescued",
                "held",
                "absolute_height_hold",
                "poses_sha256",
            ]
        )
        for k, row in initial.items():
            for a in ARMS:
                q = effects[a][k]
                v = runs[k][a] if k in runs else starts["runs"][k]
                w.writerow(
                    [
                        k,
                        a,
                        row["event"]["reason"],
                        row["receipt"]["rise_mm"] if q["rise_checks"] else "",
                        q["rise_checks"],
                        q["first_pass"],
                        q["retry"],
                        row["actions"][a] if q["retry"] else "",
                        v.get("small"),
                        v.get("ms"),
                        q["extra_cameras"],
                        q["new_builds"],
                        q["unsuccessful"],
                        q["charged"],
                        v.get("crossed"),
                        v.get("diverged"),
                        v.get("failure"),
                        q["rescued"],
                        q["success"],
                        int(v["held"]),
                        v.get("poses"),
                    ]
                )
    print(
        "RISE",
        digest(result),
        [(a, r["rescued"], r["new_builds"], r["unsuccessful"]) for a, r in result["totals"].items()],
    )
    print("PRIMARY", comparisons[0])
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", choices=RECORDS)
    p.add_argument("--shards", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/rise-report")
    a = p.parse_args()
    if a.merge:
        require(a.shards, "supply --shards")
        merge(a.merge, a.shards)
    else:
        report(a.out)
