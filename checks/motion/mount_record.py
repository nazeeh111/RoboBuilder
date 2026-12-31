"""Replay every M-drive choice, command, repair and landing against its exact input."""

from __future__ import annotations

import argparse
import math
import tempfile
from pathlib import Path

from checks.motion.beam_record import deposit, normalize
from checks.motion.mount_test import (
    FIRST,
    REFERENCE,
    RETRY,
    batches,
    cases,
    choices,
    freeze,
    inventory_check,
    read_event,
    release,
    setup,
    token,
)
from forge.io import digest, encode, read, require, sha
from forge.repair.bare_frame import DEADLINE, INITIAL
from forge.repair.chassis import HERE
from forge.repair.mount import METHODS

FILES = {"first": FIRST, "reference": REFERENCE, "retry": RETRY}
POSITIONS = HERE / "mount-centres"


def verify(row, item, action, ids, poses, used, *, reference=None):
    if action is None:
        require(row == {"omitted": True, "held": False}, "unexpected skipped intervention")
        return
    frame, small, level, fixed = (
        (item["frame"], True, 7, reference) if reference else setup(item["frame"], action)
    )
    require((frame, small, level) == (row["frame"], row["small"], row["level"]), "wrong manipulation")
    e = read_event(row["patches"])
    require(row["event"] == e and e["frame"] + 1 == len(row["patches"]), "changed or future observation")
    if e["reason"] == "incomplete":
        require(row["observed_s"] is None, "absent clock")
    else:
        require(abs(row["observed_s"] - e["frame"] * 0.125) < 0.001, "wrong frame")
    ms = fixed or release(e, small)
    key = token(frame, small, level, ms or DEADLINE)
    require(ms == row["ms"] and row["key"] == key and ids[key] == row["design_sha256"], "wrong command")
    if fixed is None and ms:
        require(ms / 1000 - row["observed_s"] >= 0.124, "insufficient latency")
    # Both assemblies have front_motor and rear_motor. This acquisition
    # already bound each event by role before computing support.
    require(row["brakes"].keys() <= {"front_motor", "rear_motor"}, "unexpected drive")
    require(normalize(row, item, poses, used, bound=True) == row, "different brakes")


def audit(stage, bank, store=POSITIONS):
    require(bank["lock"] == freeze(), "different sensor, design pool or arm")
    with tempfile.TemporaryDirectory() as tmp:
        ids = inventory_check(Path(tmp), full=False)
    require(bank["programs"] == ids, "wrong program bytes")
    prior = None
    if stage == "retry":
        prior = read(FIRST)
        require(bank["first_sha256"] == sha(FIRST) and prior["lock"] == bank["lock"], "different first rows")
    require(bank["shards"].keys() == set(map(str, batches(stage))), "missing batch")
    all_keys = set()
    for job in batches(stage):
        path = store / f"{stage}-{job}.json"
        traces = read(path)
        used = set()
        rows = {}
        expected = cases(stage, job)
        for key, item in expected.items():
            if prior and prior["runs"][key]["held"]:
                continue
            require(key not in all_keys, "duplicate row")
            all_keys.add(key)
            rows[key] = r = bank["runs"][key]
            if stage == "reference":
                verify(r, item, INITIAL, ids, traces, used, reference=int(key.split("/")[1]))
            elif stage == "first":
                verify(r, item, INITIAL, ids, traces, used)
                require(
                    r["actions"] == choices(item["frame"], read_event(r["patches"])), "changed intervention"
                )
            else:
                require(set(r) == set(METHODS), "incomplete methods")
                arms = prior["runs"][key]["actions"]
                seen = {}
                for arm, v in r.items():
                    verify(v, item, arms[arm], ids, traces, used)
                    require(seen.setdefault(arms[arm], v) == v, "same policy changed")
                # Identical large drive, first level and scene. Altered builds
                # have no corresponding equal-pixel assumption.
                common = [
                    v
                    for v in r.values()
                    if v.get("frame") == item["frame"] and not v.get("small") and v.get("level") == 6
                ]
                n = min(min(len(v["patches"]), math.ceil((v["ms"] or DEADLINE) / 125)) for v in common)
                require(
                    all(v["patches"][:n] == common[0]["patches"][:n] for v in common),
                    "different images before brake",
                )
        require(traces.keys() == used, "unused telemetry")
        meta = bank["shards"][str(job)]
        rebuilt = {**{k: v for k, v in bank.items() if k not in ("runs", "shards")}, "runs": rows}
        require(meta == {"outcomes": digest(rebuilt), "poses": sha(path)}, "changed batch")
    require(all_keys == bank["runs"].keys(), "missing or extra cases")
    return len(all_keys)


def merge(stage, folder):
    result = None
    if stage == "retry":
        audit("first", read(FIRST))
    with tempfile.TemporaryDirectory() as scratch:
        home = Path(scratch)
        for job in batches(stage):
            source = folder / f"mount-{stage}-{job}.json"
            poses = folder / f"wheels-{stage}-{job}.json"
            page = read(source)
            rows = page.pop("runs")
            if result is None:
                result = {**page, "runs": {}, "shards": {}}
            require(
                rows.keys().isdisjoint(result["runs"])
                and rows.keys() <= cases(stage, job).keys()
                and page == {k: v for k, v in result.items() if k not in ("runs", "shards")},
                "unexpected shard",
            )
            result["runs"].update(rows)
            result["shards"][str(job)] = {"outcomes": sha(source), "poses": sha(poses)}
            deposit(home / f"{stage}-{job}.json", poses.read_bytes())
        n = audit(stage, result, home)
        for p in home.glob("*.json"):
            deposit(POSITIONS / p.name, p.read_bytes())
    deposit(FILES[stage], encode(result) + b"\n")
    print("VERIFIED", stage, n, sha(FILES[stage]))
    if stage != "retry":
        print("Holds", sum(row["held"] for row in result["runs"].values()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", choices=FILES)
    p.add_argument("--shards", type=Path)
    a = p.parse_args()
    if a.merge:
        require(a.shards, "supply --shards")
        merge(a.merge, a.shards)
    else:
        for stage, path in FILES.items():
            print(stage, audit(stage, read(path)))
