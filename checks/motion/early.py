"""Shorten only the *recording horizon* in two numerical failures. Never infer a final hold."""

from __future__ import annotations

import argparse
import base64
import hashlib
import tempfile
import zlib
from pathlib import Path

import numpy as np

from checks.motion import prefix
from checks.motion.beam_record import deposit
from checks.motion.beam_test import build, witness
from checks.motion.preload_gate import machine
from checks.motion.preload_test import menus, plan
from checks.motion.records import emit
from forge.io import ROOT, encode, read, require, save, sha
from forge.repair.chassis import HERE

EARLY = HERE / "early.json"
EVIDENCE = HERE / "prefix-results.json"


def cases():
    return {k: v for k, v in read(EVIDENCE)["cases"].items() if not v["verified"]}


def lock():
    return {
        "prefix": sha(prefix.LEDGER),
        "evidence": sha(EVIDENCE),
        "source": sha(Path(__file__)),
        "plan": sha(HERE / "EARLY_PLAN.md"),
        "physical_pass": None,
    }


def collect():
    settings = plan()
    data = {**lock(), "runs": {}, "positions": {}}
    with tempfile.TemporaryDirectory() as tmp:
        for k, v in cases().items():
            item = settings[k]
            group = data["runs"][k] = {}
            until = v["earliest_brake_s"] - 0.003
            for t in menus()[item["frame"]]:
                _, file = machine(item["frame"], t, Path(tmp) / k / str(t))
                sim = build(file, item, "retry")
                rec = sim.record = prefix.Record()
                outcome = sim.run(t_max=until, stop_on_result=False, fps=200)
                raw = witness(rec.times, rec.xyz)
                token = hashlib.sha256(raw).hexdigest()
                data["positions"][token] = base64.b64encode(zlib.compress(raw, 9)).decode()
                group[str(t)] = {
                    "end_s": outcome["t_end"],
                    "goal": outcome.get("reached_goal_s"),
                    "diverged": bool(outcome["diverged"]),
                    "brakes": [q for q in outcome["events"] if q[1].endswith(": brake")],
                    "design": sha(file),
                    "token": token,
                    "count": len(rec.times),
                }
    emit("early", data)


def check(data, folder):
    require(
        {k: v for k, v in data.items() if k not in ("positions", "runs")} == lock(),
        "changed early capture settings",
    )
    require(set(data["runs"]) == set(cases()), "different unresolved cases")
    records = read(prefix.LEDGER)
    items = plan()
    report = {}
    used = set()
    for key, v in cases().items():
        observations = {}
        rows = data["runs"][key]
        old = records["runs"][key]
        require(rows.keys() == old.keys(), "missing timing alternative")
        limit = v["earliest_brake_s"]
        earliest = old[min(old)]
        item = items[key]
        for ms, r in rows.items():
            require(r["design"] == old[ms]["design"], "different schedule")
            token = r["token"]
            used.add(token)
            size = r["count"] * 13 * 8
            require(0 < size <= 350 * 13 * 8, "unexpected sample count")
            stream = zlib.decompressobj()
            raw = stream.decompress(base64.b64decode(data["positions"][token], validate=True), size + 1)
            require(
                stream.eof
                and not stream.unused_data
                and not stream.unconsumed_tail
                and len(raw) == size
                and hashlib.sha256(raw).hexdigest() == token,
                "bad pre-brake samples",
            )
            table = np.frombuffer(raw, dtype="<f8").reshape(-1, 13)
            time = table[:, 0]
            require(
                np.isfinite(table).all()
                and np.allclose(np.diff(time), 0.01, atol=0.0006)
                and 0 <= time[0] < 0.001
                and time[-1] < limit,
                "incorrect time sequence",
            )
            active = table[time >= earliest["goal"] - 1e-6]
            pos = active[:, 1:].reshape(-1, 4, 3) * 1000
            x = pos[:, :, 0] - item["crest_mm"]
            y = np.abs(pos[:, :, 1])
            z = pos[:, :, 2] - item["height_mm"]
            bad = np.flatnonzero(((x < 0) | (x > 352) | (y > 152) | (z < 20)).any(axis=1))
            loss = round(float(active[bad[0], 0]), 4) if len(bad) else None
            old_bytes = zlib.decompress(
                base64.b64decode(records["positions"][earliest["token"]], validate=True)
            )
            observations[ms] = {
                "first_loss_s": loss,
                "same_as_first": old_bytes.startswith(active.tobytes()) and bool(len(active)),
                "no_brake": not r["brakes"],
                "independent_goal": r["goal"],
                "samples": r["count"],
                "observed": bool(
                    not r["diverged"]
                    and r["end_s"] >= limit - 0.004
                    and not r["brakes"]
                    and r["goal"] == earliest["goal"]
                    and loss is not None
                    and loss == prefix.matches()[key]["first_loss_s"]
                    and loss + 0.009 < limit
                ),
            }
        report[key] = {
            "times": observations,
            "same_prefix_bytes": len({r["token"] for r in rows.values()}) == 1,
            "loss_seen_at_all_times": all(o["observed"] for o in observations.values()),
        }
    require(used == data["positions"].keys(), "unused positions")
    result = {
        "scope": "Independent short captures before any brake. No change to ten-second failures or 3.4 s audit.",
        "physical_pass": None,
        "executions": sum(len(r) for r in data["runs"].values()),
        "cases": report,
    }
    save(folder / "early-results.json", result)
    print(
        "EARLY",
        result["executions"],
        [(k, v["same_prefix_bytes"], v["loss_seen_at_all_times"]) for k, v in report.items()],
    )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    a = p.add_mutually_exclusive_group()
    a.add_argument("--acquire", action="store_true")
    a.add_argument("--deposit", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/early-report")
    arg = p.parse_args()
    if arg.acquire:
        collect()
    else:
        data = read(arg.deposit or EARLY)
        check(data, arg.out)
        if arg.deposit:
            deposit(EARLY, encode(data) + b"\n")
