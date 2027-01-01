"""A fresh, short replay up to the common pre-brake interval. Does not rescore any longer trial."""

from __future__ import annotations

import argparse
import base64
import hashlib
import tempfile
import zlib
from pathlib import Path

import numpy as np

from checks.containment import WHEELS
from checks.motion.beam_record import deposit
from checks.motion.beam_test import build, witness
from checks.motion.preload_gate import machine
from checks.motion.preload_test import RETRY, menus, plan
from checks.motion.records import emit
from checks.motion.unused import DATA, unique
from forge.io import ROOT, encode, read, require, save, sha
from forge.repair.chassis import HERE

LOCK = HERE / "unused-results.json"
LEDGER = HERE / "prefix.json"


def matches():
    entries = read(LOCK)["cases"]
    return {k: v for k, v in entries.items() if not v["held_ms"] and v["first_loss_s"] is not None}


def inputs():
    return {
        "audit": sha(DATA),
        "summary": sha(LOCK),
        "source": sha(Path(__file__)),
        "plan": sha(HERE / "PREFIX_PLAN.md"),
        "physical_trials": 0,
        "physical_pass": None,
    }


class Record:
    def __init__(self):
        self.times = []
        self.xyz = []

    def append(self, pose):
        t = pose["t"]
        if t >= 0 and t >= 0.01 * len(self.times) - 0.0001:
            self.times.append(t)
            self.xyz.append([pose["parts"][n][0] for n in WHEELS])


def test_one(folder, item, ms, limit):
    _, path = machine(item["frame"], ms, folder)
    sim = build(path, item, "retry")
    sensor = sim.record = Record()
    r = sim.run(t_max=3.4, stop_on_result=False, fps=200)
    ts = np.asarray(sensor.times)
    goal = r.get("reached_goal_s")
    i = np.searchsorted(ts, goal - 1e-6) if goal is not None else len(ts)
    j = np.searchsorted(ts, limit - 0.001)
    raw = witness(ts[i:j], np.asarray(sensor.xyz)[i:j]) if j > i else b""
    return {
        "design": sha(path),
        "brakes": {e.split(":")[0]: float(t) for t, e in r["events"] if e.endswith(": brake")},
        "goal": goal,
        "diverged": bool(r["diverged"]),
        "end_s": r["t_end"],
        "count": max(0, int(j - i)),
        "token": hashlib.sha256(raw).hexdigest(),
    }, raw


def acquire():
    data = {**inputs(), "runs": {}, "positions": {}}
    items = plan()
    with tempfile.TemporaryDirectory() as tmp:
        for k, v in matches().items():
            group = data["runs"][k] = {}
            for t in menus()[items[k]["frame"]]:
                row, raw = test_one(Path(tmp) / k / str(t), items[k], t, v["earliest_fired_s"])
                group[str(t)] = row
                data["positions"][row["token"]] = base64.b64encode(zlib.compress(raw, 9)).decode()
            print("PREFIX", k, len({q["token"] for q in group.values()}), flush=True)
    emit("prefix", data)


def inspect(data, folder):
    require({k: q for k, q in data.items() if k not in ("runs", "positions")} == inputs(), "wrong inputs")
    require(data["runs"].keys() == matches().keys(), "wrong test set")
    evidence = {}
    used = set()
    items = plan()
    origin = read(RETRY)["runs"]
    other = read(DATA)["runs"]
    for k, v in matches().items():
        group = data["runs"][k]
        reference = {**unique(origin[k]), **{int(t): q for t, q in other[k].items()}}
        require(set(group) == set(map(str, reference)), "missing a program")
        earliest = v["earliest_fired_s"]
        losses = []
        examples = []
        all_valid = True
        for t, r in group.items():
            old = reference[int(t)]
            require(r["design"] == old["design_sha256"], "program changed")
            token = r["token"]
            used.add(token)
            n = r["count"]
            require(type(n) is int and 0 <= n <= 350, "wrong duration")
            d = zlib.decompressobj()
            raw = d.decompress(base64.b64decode(data["positions"][token], validate=True), n * 13 * 8 + 1)
            require(
                d.eof
                and not d.unused_data
                and not d.unconsumed_tail
                and len(raw) == n * 13 * 8
                and hashlib.sha256(raw).hexdigest() == token,
                "bad pose bytes",
            )
            xyz = np.frombuffer(raw, dtype="<f8").reshape(n, 13)
            require(np.isfinite(xyz).all(), "bad coordinates")
            if not n or r["goal"] is None:
                all_valid = False
                losses.append(None)
                continue
            time = xyz[:, 0]
            require(
                np.allclose(np.diff(time), 0.01, atol=0.0006)
                and -0.0001 <= time[0] - r["goal"] < 0.0106
                and time[-1] < earliest - 0.001 + 1e-9,
                "wrong common prefix",
            )
            pos = xyz[:, 1:].reshape(n, 4, 3) * 1000
            examples.append(pos)
            x = pos[:, :, 0] - items[k]["crest_mm"]
            y = np.abs(pos[:, :, 1])
            z = pos[:, :, 2] - items[k]["height_mm"]
            bad = np.flatnonzero(((x < 0) | (x > 352) | (y > 152) | (z < 20)).any(axis=1))
            loss = round(float(time[bad[0]]), 4) if len(bad) else None
            losses.append(loss)
            all_valid &= bool(
                loss is not None
                and loss == v["first_loss_s"]
                and loss + 0.009 < earliest
                and not r["diverged"]
                and r["brakes"] == old["brakes"]
                and set(r["brakes"]) == {"motor_f", "motor_r"}
                and min(r["brakes"].values()) >= earliest
            )
        same = bool(examples and len(examples) == len(group) and len({len(x) for x in examples}) == 1)
        delta = float(np.ptp(np.stack(examples), axis=0).max()) if same else None
        evidence[k] = {
            "same_prefix_bytes": len({r["token"] for r in group.values()}) == 1,
            "largest_delta_mm": delta,
            "loss_s": losses,
            "earliest_brake_s": earliest,
            "lead_ms": round(1000 * (earliest - v["first_loss_s"])),
            "verified": bool(all_valid and same),
        }
    require(data["positions"].keys() == used, "unexpected prefix")
    result = {
        "scope": "Separate 3.4 s reruns only. No repair or new grade.",
        "physical_pass": None,
        "executions": sum(len(v) for v in data["runs"].values()),
        "verified": sum(v["verified"] for v in evidence.values()),
        "cases": evidence,
    }
    save(folder / "prefix-results.json", result)
    print(
        "VERIFIED PREFIX",
        result["verified"],
        "cases of",
        len(evidence),
        result["executions"],
        "short simulations",
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acquire", action="store_true")
    parser.add_argument("--deposit", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "out/prefix-report")
    args = parser.parse_args()
    if args.acquire:
        acquire()
    else:
        data = read(args.deposit or LEDGER)
        inspect(data, args.out)
        if args.deposit:
            deposit(LEDGER, encode(data) + b"\n")
