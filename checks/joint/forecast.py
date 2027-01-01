"""Predict future positions without using any of the changed-gain position streams."""

from __future__ import annotations

import argparse
import hashlib
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from checks.joint.archives import PROFILES, RATE, ROOT_DATA
from forge.io import ROOT, digest, read, require, save, sha
from forge.joint.compare import choices, plan_query, risk_table, update
from forge.joint.dynamics import Engine, Link
from forge.joint.identify import STOCK, Observation

KEYS = ("ideal", "unchanged", "scaled", "nominal", "coulomb", "single", "ensemble", "transport")
ARMS = ("none", "fixed", "spread", "decision")
LIMIT = np.deg2rad(5.0)
PRICE = np.deg2rad(0.1)
FILES = (
    "study/joint/PLAN.md",
    "study/joint/PHYSICAL.md",
    "native/joint.cpp",
    "forge/joint/identify.py",
    "forge/joint/dynamics.py",
    "forge/joint/compare.py",
    "checks/joint/archives.py",
    "checks/joint/forecast.py",
)


def lock():
    return {k: sha(ROOT / k) for k in FILES}


def center(name):
    if name.startswith("ST"):
        return STOCK["serial"]
    if name.startswith("J"):
        return STOCK["current"]
    require(name.startswith("MD"), "unknown drive")
    return STOCK["voltage"]


def calibrator(name):
    key = name.split("-")[0]
    return {"ST3025": "ST3025-157-0004", "J288": "J288-075-0055"}.get(key, key + "-100-0061")


def device_rows(folder, stage):
    """Open only the lowest-gain observations. Group by name, split and intervention, never by grade."""
    stages = ("dev",) if stage == "dev" else ("dev", "transfer", "last")
    # J288 uses one light reference from dev. Every MD source is within its own output.
    stages = [st for st in stages if st in ("dev", stage)]
    rows = {}
    groups = defaultdict(lambda: defaultdict(list))
    for st in stages:
        for key, r in read(folder / st / "manifest.json")["rows"].items():
            if r["profile"] not in PROFILES:
                continue
            if st != stage and r["setup"] != "J288-075-0055":
                continue
            require(len(key) == 64 and all(c in "0123456789abcdef" for c in key), "invalid ID")
            require(r["split"] == st and key not in rows, "duplicate input")
            rows[key] = r
            groups[r["setup"], r["profile"]][tuple(r["input"])].append(key)
    streams = {}
    for (name, profile), bundle in sorted(groups.items()):
        key = next((k for k in bundle[min(bundle)] if rows[k]["status"] == "complete"), None)
        if not key:
            continue
        v = rows[key]
        stream = np.load(folder / v["split"] / (key + ".npy"), allow_pickle=False)
        require(
            hashlib.sha256(stream.astype("<f8").tobytes()).hexdigest() == v["trace_sha"],
            "different observation",
        )
        streams[name, profile] = (
            key,
            Observation(Link(*v["rig"]), tuple(v["input"]), stream[0], stream[1], 1 / RATE),
        )
    return rows, groups, streams


def allocation(folder, stage):
    rows, groups, streams = device_rows(folder, stage)
    cases = []
    missed = Counter()
    for (name, profile), options in sorted(groups.items()):
        first = options[min(options)][0]
        if rows[first]["split"] != stage:
            continue
        for mode, source in (("same", name), ("move", calibrator(name))):
            if mode == "move" and source == name:
                continue
            key = (source, profile)
            if key not in streams:
                missed[mode + "_no_reference"] += 1
                continue
            origin, sample = streams[key]
            # Only the new drawing and assigned settings are supplied for transfer.
            target = Link(*rows[first]["rig"])
            gains = sorted(options)[1:]
            if not gains:
                missed[mode + "_no_change"] += 1
                continue
            ids = [options[g] for g in gains]
            extra = []
            if mode == "same":
                extra = [streams[name, x] for x in PROFILES if x != profile and (name, x) in streams]
            cases.append((mode, name, profile, origin, sample, target, gains, ids, extra))
    disclosed = {key for key, _ in streams.values()}
    hidden = {k for c in cases for group in c[-2] for k in group}
    require(not (disclosed & hidden), "changed gain also used as observation")
    return cases, {
        "unassigned": dict(missed),
        "unique_targets": len(hidden),
        "references": len({c[3] for c in cases}),
        "target_id_hash": digest(sorted(hidden)),
    }


def purchase(engine, sample, gains, group, fit, extra):
    """Each arm can read only its selected response. Cost is charged even on refusal."""
    views = {}
    for i, (_key, probe) in enumerate(extra):
        # A known reset at vertical. Do not peek at the probe's measured starting angle.
        views[i] = engine.simulate(fit.models, probe.link.run(*probe.gains), probe.command, probe.step)
    eps = max(0.012, float(fit.fit_rad[0]) * 1.2)
    buy, values = plan_query(group.losses, views, eps, prices={i: PRICE for i in views}, stop=LIMIT)
    spread = max(views, key=lambda i: values[i]["rms_spread"], default=None)
    actions = {}
    for label, index in zip(ARMS, (None, 0 if views else None, spread, buy), strict=True):
        risk = group.losses.mean(axis=0)
        if index is not None:
            reply = extra[index][1].position
            weights = update(views[index], reply, eps)
            risk = weights @ group.losses if weights is not None else None
        actions[label] = {
            "probe": None if index is None else extra[index][0],
            "candidate": int(np.argmin(risk)) if risk is not None and risk.min() <= LIMIT else None,
            "rejected": risk is None,
        }
    return actions


def predict(folder, stage, out, workers):
    require(not out.exists() and not out.is_symlink(), "choose a fresh forecast folder")
    cases, inventory = allocation(folder, stage)
    engine = Engine(workers)
    out.mkdir(parents=True)
    started = time.perf_counter()
    decisions = {}
    for j, (mode, name, profile, origin, z, target, gains, ids, extra) in enumerate(cases):
        y, group, models = choices(engine, z, center(name), target, gains)
        require(tuple(y) == KEYS, "changed methods")
        actions = purchase(engine, z, gains, group, models, extra) if mode == "same" else {}
        # Do not publish trajectories copied from the raw references. Commit
        # every forecast by content hash. Recreate the full arrays to grade.
        table = np.stack(list(y.values()))
        require(np.isfinite(table).all(), "invalid forecast")
        point = risk_table(table, z.command)
        path = f"{j:03}.npy"
        with (out / path).open("xb") as f:
            np.save(f, table, allow_pickle=False)
        decisions[path] = {
            "setup": name,
            "profile": profile,
            "mode": mode,
            "start": origin,
            "gains": gains,
            "targets": ids,
            "sha256": sha(out / path),
            "tracking_rad": point.round(8).tolist(),
            "scale": (group.spread + max(0.005, float(models.fit_rad[0]))).round(8).tolist(),
            "decisions": actions,
            "fit_rad": round(float(models.fit_rad[0]), 8),
        }
        if j % 10 == 0:
            print(stage, j, len(cases), engine.runs, flush=True)
    ticket = {
        "stage": stage,
        "files": lock(),
        "methods": KEYS,
        "counts": inventory,
        "simulations": engine.runs,
        "samples": engine.samples,
        "records": decisions,
    }
    p = save(out / "forecast.json", ticket)
    print(
        "FORECAST",
        sha(p),
        len(cases),
        inventory,
        engine.runs,
        round(time.perf_counter() - started, 3),
        flush=True,
    )
    return ticket


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("dev", "transfer", "last"))
    parser.add_argument("--folder", default=ROOT_DATA, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--workers", default=1, type=int)
    args = parser.parse_args()
    predict(args.folder, args.stage, args.out, args.workers)
