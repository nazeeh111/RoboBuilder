"""Check sensor provenance and recompute every scored hold from archived 100 Hz poses."""

from __future__ import annotations

import argparse
import base64
import hashlib
import math
import tempfile
import zlib
from copy import deepcopy
from pathlib import Path

import numpy as np

from checks.containment import accepted, measure
from checks.motion.beam_test import (
    ARMS,
    FIRST,
    RETRY,
    batch_ids,
    belongs,
    freeze,
    options,
    plan,
)
from forge.io import encode, read, require, sha
from forge.repair.bare_frame import DEADLINE, FRAMES, INITIAL, robot
from forge.repair.beam import TIMES, decide, red_event
from forge.repair.chassis import HERE

POSES = HERE / "wheel-centres"
PATHS = {"first": FIRST, "retry": RETRY}
NAMES = {
    "B88": {"motor_f": "motor_f", "motor_r": "motor_r"},
    "D112": {"front_motor": "motor_f", "rear_motor": "motor_r"},
}


def programs():
    with tempfile.TemporaryDirectory() as tmp:
        return {
            f"{frame}/{ms}": sha(robot(frame, ms, Path(tmp) / frame / str(ms))[1])
            for frame in FRAMES
            for ms in (*TIMES, DEADLINE)
        }


def unpack(blob, token):
    # Recover the exact little-endian binary64 samples, not a rounded series.
    decoder = zlib.decompressobj()
    raw = decoder.decompress(base64.b64decode(blob, validate=True), 501 * 13 * 8 + 1)
    require(
        len(raw) == 501 * 13 * 8 and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
        "invalid wheel record length",
    )
    b = np.frombuffer(raw, dtype=np.uint8).reshape(13, 8, 501).transpose(2, 0, 1).copy().tobytes()
    require(hashlib.sha256(b).hexdigest() == token, "different wheel record")
    m = np.frombuffer(b, dtype="<f8").reshape(501, 13)
    require(np.isfinite(m).all(), "non-finite wheel pose")
    return m[:, 0], m[:, 1:].reshape(501, 4, 3)


def normalize(row, item, witnesses, used, *, bound=False):
    """Recover native brake names for the two motor families before applying the common test."""
    require("native_hold" not in row, "correction applied twice")
    if "omitted" in row:
        require(row == {"held": False, "omitted": "no first-film time"}, "bad omission")
        return row
    complete = row["complete"]
    require(complete == bool(not row["diverged"] and row["end_s"] >= 9.999), "incorrect run status")
    brakes = row["brakes"]
    mapping = NAMES["D112"] if bound else NAMES[item["frame"]]
    if bound:
        require(item["frame"] in ("D112", "SF104"), "expected a twin M-drive layout")
    require(brakes.keys() <= mapping.keys(), "unrecognized motor")
    # An unstable MuJoCo step can reset d.time before the solver reports
    # divergence. Keep the original clocks but never credit a reset.
    end = row["end_s"]
    if end < 0:
        require(
            row["diverged"]
            and row["failure"] == "simulation diverged"
            and not row["held"]
            and not complete
            and row["window"] is None,
            "unexplained clock reset",
        )
        end = 10.0
    require(
        all((row["ms"] or DEADLINE) / 1000 - 0.0001 <= t <= end + 0.001 for t in brakes.values()),
        "brake out of time range",
    )
    goal = row["goal_s"]
    window = row["window"]

    def credit(r):
        return bool(r["ms"] and r["complete"] and accepted(r))

    require(credit(row) == row["held"], "different original score")
    if window is None:
        require(
            "poses" not in row and (not complete or goal is None or goal > 4.989), "missing support evidence"
        )
        return row
    token = row["poses"]
    require(complete and goal is not None and token in witnesses, "missing positions")
    times, xyz = unpack(witnesses[token], token)
    require(
        -0.0001 <= times[0] - goal < 0.0106 and times[-1] <= row["end_s"] + 0.001,
        "wrong measurement interval",
    )
    used.add(token)

    def replay(events):
        return measure(xyz, times, goal, item["crest_mm"] / 1000, item["height_mm"] / 1000, events)

    corrected = replay({mapping[k]: v for k, v in brakes.items()})
    require((corrected if bound else replay(brakes)) == window, "changed hold telemetry")
    if corrected == window:
        return row
    require(
        item["frame"] == "D112" and {**window, "brakes_in_time": True} == corrected,
        "unexpected change to recorded window",
    )
    output = {
        **row,
        "window": corrected,
        "native_hold": {"brakes_in_time": window["brakes_in_time"], "held": row["held"]},
    }
    output["held"] = credit(output)
    return output


def original(row):
    if "native_hold" not in row:
        return row
    v = deepcopy(row)
    prior = v.pop("native_hold")
    v["window"]["brakes_in_time"] = prior["brakes_in_time"]
    v["held"] = prior["held"]
    return v


def verify(row, item, action, ids, witnesses, used):
    require(normalize(original(row), item, witnesses, used) == row, "incorrectly mapped brakes")
    if action is None:
        require("omitted" in row, "unissued retry")
        return
    require("omitted" not in row, "missing trial")
    bare = decide(row["patches"])
    red = red_event(row["marked_x"], item["span_mm"], item["crest_mm"])
    seen = {}
    for key, series, e in (("bare", row["patches"], bare), ("red", row["marked_x"], red)):
        require(e == row[key] and len(series) == e["frame"] + 1, "unexpected event or future observation")
        if e["reason"] != "incomplete":
            seen[key] = e["frame"] * 0.125
    require(
        row["observed_s"].keys() == seen.keys()
        and all(abs(row["observed_s"][k] - t) < 0.001 for k, t in seen.items()),
        "wrong video clock",
    )
    dynamic = type(action) is str
    ms = row[action]["ms"] if dynamic else action
    require(
        row["ms"] == ms and row["design_sha256"] == ids[f"{item['frame']}/{ms or DEADLINE}"],
        "different program",
    )
    if dynamic and ms:
        require(ms / 1000 - row["observed_s"][action] >= 0.124, "too little time to change the command")


def paired(group, actions):
    cache = {}
    for arm, r in group.items():
        require(cache.setdefault(actions[arm], r) == r, "identical policy mismatch")
    active = [v for v in group.values() if "omitted" not in v]
    first_change = min(math.ceil((v["ms"] or DEADLINE) / 125) for v in active)
    for key in ("patches", "marked_x"):
        n = min(first_change, min(len(v[key]) for v in active))
        require(all(v[key][:n] == active[0][key][:n] for v in active), "unmatched camera before brake")


def check(stage, data, poses=POSES):
    ids = programs()
    require(data["lock"] == freeze() and data["programs"] == ids, "changed code or geometry")
    items = plan()
    if stage == "retry":
        prior = read(FIRST)
        require(
            data["first_sha256"] == sha(FIRST) and data["lock"] == prior["lock"], "changed first outcomes"
        )
        items = {k: i for k, i in items.items() if not prior["runs"][k]["held"]}
    require(items.keys() == data["runs"].keys(), "missing or extra observation")
    require(data["shards"].keys() == set(map(str, batch_ids(stage))), "missing shards")
    for job in batch_ids(stage):
        tag = str(job)
        subset = {k: i for k, i in items.items() if belongs(stage, job, i)}
        base = {k: v for k, v in data.items() if k not in ("shards", "runs")}
        raw = {}
        used = set()
        path = poses / f"{stage}-{job}.json"
        meta = data["shards"][tag]
        require(sha(path) == meta["poses"], "modified pose archive")
        traces = read(path)
        for k, i in subset.items():
            r = data["runs"][k]
            if stage == "first":
                verify(r, i, INITIAL, ids, traces, used)
                require(r["actions"] == options(r["bare"]), "different proposed change")
                raw[k] = original(r)
            else:
                require(set(r) == set(ARMS), "missing arm")
                choices = prior["runs"][k]["actions"]
                require(choices == options(decide(prior["runs"][k]["patches"])), "unclean policy input")
                for a, v in r.items():
                    verify(v, i, choices[a], ids, traces, used)
                paired(r, choices)
                raw[k] = {a: original(v) for a, v in r.items()}
        require(traces.keys() == used, "unused positions")
        before = hashlib.sha256(encode({**base, "runs": raw})).hexdigest()
        require(before == meta["original"], "unrecoverable original records")
    return len(items)


def deposit(path, raw):
    require(
        not path.is_symlink() and (not path.exists() or path.read_bytes() == raw),
        "refusing to replace " + path.name,
    )
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)


def merge(stage, folder):
    if stage == "retry":
        check("first", read(FIRST))
    data = None
    items = plan()
    native = changed = 0
    with tempfile.TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        for job in batch_ids(stage):
            path = folder / f"beam-{stage}-{job}.json"
            poses = folder / f"pose-{stage}-{job}.json"
            batch = read(path)
            rows = batch.pop("runs")
            if data is None:
                data = {**batch, "runs": {}, "shards": {}}
            require(
                batch == {k: v for k, v in data.items() if k not in ("runs", "shards")}
                and all(k in items and belongs(stage, job, items[k]) for k in rows),
                "wrong acquisition batch",
            )
            traces = read(poses)
            used = set()
            data["shards"][str(job)] = {"original": sha(path), "poses": sha(poses)}
            deposit(tmp / f"{stage}-{job}.json", poses.read_bytes())
            for k, r in rows.items():
                source = {"start": r} if stage == "first" else r
                normalized = {a: normalize(v, items[k], traces, used) for a, v in source.items()}
                native += sum("native_hold" in v for v in normalized.values())
                changed += sum(source[a]["held"] != v["held"] for a, v in normalized.items())
                data["runs"][k] = normalized["start"] if stage == "first" else normalized
        n = check(stage, data, tmp)
        for p in tmp.glob("*.json"):
            deposit(POSES / p.name, p.read_bytes())
    deposit(PATHS[stage], encode(data) + b"\n")
    print(
        "Verified",
        stage,
        n,
        "cases",
        native,
        "logical brake flags mapped",
        changed,
        "hold credits changed",
        sha(PATHS[stage]),
    )
    if stage == "first":
        print("Failed starts", sum(not r["held"] for r in data["runs"].values()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", choices=tuple(PATHS))
    p.add_argument("--shards", type=Path)
    args = p.parse_args()
    if args.merge:
        require(args.shards, "supply --shards")
        merge(args.merge, args.shards)
    else:
        for s, path in PATHS.items():
            print(s, check(s, read(path)))
