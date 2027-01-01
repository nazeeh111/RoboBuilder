"""Post-score audit of every unused, admitted preload time on every failed configuration."""

from __future__ import annotations

import argparse
import csv
import hashlib
import tempfile
from pathlib import Path

from checks.motion import preload_report as audit
from checks.motion.beam_record import deposit
from checks.motion.preload_test import (
    ANGLES,
    FIRST,
    GATE,
    RETRY,
    freeze,
    menus,
    packed,
    plan,
    trial,
    verify,
)
from checks.motion.records import emit
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.repair.chassis import HERE

DATA = HERE / "unused.json"
FOLDER = HERE / "unused-centres"


def base():
    return {
        "lock": digest(freeze()),
        "first": sha(FIRST),
        "retry": sha(RETRY),
        "source": sha(Path(__file__)),
        "plan": sha(HERE / "UNUSED_PLAN.md"),
    }


def unique(group):
    result = {}
    for row in group.values():
        old = result.setdefault(row["ms"], row)
        require(
            all(
                old.get(k) == row.get(k)
                for k in ("design_sha256", "brakes", "poses", "held", "crossed", "window")
            ),
            "ambiguous reuse",
        )
    return result


def missing(group, item):
    observed = unique(group)
    return [t for t in menus()[item["frame"]] if t not in observed]


def cases(job):
    inputs = plan()
    for key, rows in read(RETRY)["runs"].items():
        if int(key.split("/")[0]) == job:
            yield key, inputs[key], rows


def acquire(job):
    store = base()
    store["runs"] = {}
    witnesses = {}
    with tempfile.TemporaryDirectory() as tmp:
        for key, item, group in cases(job):
            records = store["runs"][key] = {}
            for ms in missing(group, item):
                row, raw = trial(Path(tmp) / key / str(ms), item, "retry", ms)
                if raw:
                    token = hashlib.sha256(raw).hexdigest()
                    witnesses[token] = packed(raw)
                    row["poses"] = token
                records[str(ms)] = row
            print("AUDIT", key, len(records), flush=True)
    emit("unused", store)
    emit("unused-support", witnesses)


def check(data, directory=FOLDER):
    meta = base()
    ids = verify(read(GATE), full=False)
    runs = data["runs"]
    require(
        set(runs) == set(read(RETRY)["runs"])
        and {k: v for k, v in data.items() if k not in ("runs", "shards")} == meta,
        "wrong audit inputs",
    )
    require(set(data["shards"]) == set(map(str, ANGLES)), "missing jobs")
    extra = {}
    for job in ANGLES:
        path = directory / f"{job}.json"
        poses = read(path)
        used = set()
        jobs = {}
        for key, item, group in cases(job):
            records = jobs[key] = runs[key]
            require(set(records) == set(map(str, missing(group, item))), "not the full menu")
            extra[key] = {}
            for t, v in records.items():
                audit.verify_trial(item, v, "retry", int(t), ids, poses, used)
                extra[key][int(t)] = audit.margin(v, item, poses)
        require(
            used == poses.keys()
            and data["shards"][str(job)] == {"runs": digest({**meta, "runs": jobs}), "poses": sha(path)},
            "changed traces",
        )
    return extra


def merge(folder):
    data = {**base(), "runs": {}, "shards": {}}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for job in ANGLES:
            path = folder / f"unused-{job}.json"
            shard = read(path)
            rows = shard.pop("runs")
            require(shard == base() and set(rows).isdisjoint(data["runs"]), "different assignment")
            data["runs"].update(rows)
            w = folder / f"unused-support-{job}.json"
            data["shards"][str(job)] = {"runs": sha(path), "poses": sha(w)}
            deposit(root / f"{job}.json", w.read_bytes())
        check(data, root)
        for f in root.iterdir():
            deposit(FOLDER / f.name, f.read_bytes())
    deposit(DATA, encode(data) + b"\n")


def grade(folder):
    data = read(DATA)
    extra = check(data)
    starts = read(FIRST)
    groups = read(RETRY)
    base_margin = audit.audit("retry", groups)
    by_key = {}
    rows = []
    for key, group in groups["runs"].items():
        known = unique(group)
        book = {**known, **{int(t): v for t, v in data["runs"][key].items()}}
        slots = sorted(book)
        require(slots == list(menus()[key.split("/")[-1]]), "incomplete timing menu")
        strict = {**{v["ms"]: base_margin[key][a] for a, v in group.items()}, **extra[key]}
        success = [ms for ms in slots if book[ms]["held"]]
        chosen = group["guard"]
        earliest = book[slots[0]]
        latest = book[slots[-1]]

        def violation(r):
            return (r["window"] or {}).get("first_support_violation_s")

        def fired(r):
            return min(r["brakes"].values(), default=None)

        before = bool(
            violation(earliest) is not None
            and fired(earliest) is not None
            and violation(earliest) < fired(earliest)
        )
        identical = before and all(
            violation(v) == violation(earliest) and fired(v) is not None and fired(v) > violation(earliest)
            for v in book.values()
        )
        stuck = all(v["failure"] == "stuck" and not v["crossed"] for v in book.values())
        reason = (
            "held"
            if chosen["held"]
            else "another admitted time held"
            if success
            else "support lost before every brake"
            if identical
            else "stuck at every admitted time"
            if stuck
            else "no admitted time held"
        )
        by_key[key] = {
            "selected_ms": chosen["ms"],
            "status": reason,
            "held_ms": success,
            "margin_ms": [t for t in slots if strict[t]],
            "earliest_fired_s": fired(earliest),
            "first_loss_s": violation(earliest),
            "latest_requested_ms": latest["ms"],
        }
        for t in slots:
            v = book[t]
            rows.append(
                [
                    key,
                    t,
                    int(t not in known),
                    int(t == chosen["ms"]),
                    v["crossed"],
                    v["held"],
                    int(strict[t]),
                    v["failure"],
                    violation(v),
                    fired(v),
                    v["design_sha256"],
                    v.get("poses"),
                ]
            )
    from collections import Counter

    result = {
        "scope": "Post-score timing audit only. No physical trial or new controller.",
        "physical_trials": 0,
        "physical_pass": None,
        "firsts": len(starts["runs"]),
        "retries": len(by_key),
        "schedules": len(rows),
        "additional": sum(row[2] for row in rows),
        "with_any_hold": sum(bool(r["held_ms"]) for r in by_key.values()),
        "with_extra_margin": sum(bool(r["margin_ms"]) for r in by_key.values()),
        "status": dict(Counter(v["status"] for v in by_key.values())),
        "cases": by_key,
    }
    save(folder / "unused-results.json", result)
    with (folder / "unused.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "case",
                "ms",
                "additional",
                "selected",
                "crossed",
                "held",
                "extra_margin",
                "failure",
                "support_loss_s",
                "earliest_brake_s",
                "design_sha256",
                "poses_sha256",
            ]
        )
        w.writerows(rows)
    print("AUDITED", digest(result), {k: v for k, v in result.items() if k != "cases"})
    return result


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    g = cmd.add_mutually_exclusive_group()
    g.add_argument("--angle", type=int, choices=ANGLES)
    g.add_argument("--merge", type=Path)
    cmd.add_argument("--out", type=Path, default=ROOT / "out/unused-report")
    arg = cmd.parse_args()
    if arg.angle:
        acquire(arg.angle)
    else:
        if arg.merge:
            merge(arg.merge)
        grade(arg.out)
