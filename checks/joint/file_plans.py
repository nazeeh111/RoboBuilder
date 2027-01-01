"""One-way planning stage. Takes one anonymous drawing + position record per item.
Writes frozen controls for *all* compatible measurement cells. No simulator judge here.
"""

from __future__ import annotations

import argparse
import json
import time
import zlib
from pathlib import Path

import numpy as np

from forge.io import digest, encode, require
from forge.joint.choice import decide, gauges, meter
from forge.joint.design import Program, evaluate, saturate, solve
from forge.joint.dynamics import Engine
from forge.joint.evidence import explain
from forge.joint.session import BUDGET, Rig, analyze, audit, parse_trace


def file(item):
    require(set(item) == {"trace", "task"}, "unexpected information")
    rig = Rig.parse(item["task"])
    z = parse_trace(rig, item["trace"])
    eng = Engine(1)
    started = time.perf_counter()
    session = analyze(rig, z, engine=eng)
    plan = session.proposal
    bank = session.bank
    fit_runs = eng.runs - (plan.report["simulations"] if plan else 0)
    base_time = time.perf_counter() - started
    records = {}
    costs = {}
    paths = {}

    def record(program, forecast=None, worst=None):
        if program is None:
            return {"id": None, "predicted": None, "worst": None}
        program.verify(rig)
        key = digest(program.record())[:18]
        require(key not in records or records[key] == program.record(), "inconsistent plan")
        records[key] = program.record()
        return {"id": key, "predicted": forecast, "worst": worst}

    def path(name, decision, probe=0.0, angle=None):
        paths[name] = {"cases": [decision], "ends": [], "price": probe, "angle": angle}

    # A direct correction and a maximum stiffness rule need no predictions.
    seen = np.flatnonzero(np.isfinite(z.position))
    actual = np.interp(np.arange(len(z.position)), seen, z.position[seen])
    for name, gains, cmd in [
        ("bare", rig.gains, z.command),
        ("direct", rig.gains, saturate(rig, z.command + rig.profile()[0] - actual)),
        ("simple", (rig.p_range[1], rig.gains[1]), z.command),
    ]:
        path(name, record(Program((), gains, cmd)))
        costs[name] = [0, 0.0, 0]

    def freeze(b, p, d):
        if d.chosen is None:
            return record(None)
        decision, extra = audit(eng, rig, b, p, d)
        if extra is None:
            return record(None)
        return record(decision.program(p), 1.0, round(float(extra[-1].max()), 6))

    def conditional(name, mode):
        if mode == "never" or not rig.contact:
            d = decide(rig, plan)(tuple(range(len(bank.models))))
        else:
            d = meter(rig, bank, plan, mode=mode)
        if d.action != "measure":
            path(name, freeze(bank, plan, d))
            return
        angle = d.inquiry["read_deg"]
        _, _, _, lo, hi = next(g for g in gauges(rig, bank.models) if abs(g[0] - angle) < 1.0e-6)
        # The compatibility rule is constant on each open interval. Store
        # singleton boundaries as well, including the 1e-10 comparison slack.
        edges = np.unique(np.r_[lo - 1.0e-10, hi + 1.0e-10])
        at = np.empty(2 * len(edges) + 1)
        at[::2] = np.r_[edges[0] - 1.0, (edges[1:] + edges[:-1]) / 2.0, edges[-1] + 1.0]
        at[1::2] = edges
        select = decide(rig, plan)
        seen = {}
        cases = []
        for v in at:
            ids = tuple(np.flatnonzero((lo - 1.0e-10 <= v) & (v <= hi + 1.0e-10)).tolist())
            if ids not in seen:
                seen[ids] = freeze(bank, plan, select(ids)) if ids else record(None)
            cases.append(seen[ids])
        paths[name] = {"cases": cases, "ends": edges.tolist(), "price": d.inquiry["cost"], "angle": angle}

    for name, mode in [("adaptive", "value"), ("commit", "never"), ("full", "full"), ("first", "first")]:
        prev = eng.runs
        start = time.perf_counter()
        if plan is not None:
            conditional(name, mode)
        else:
            path(name, record(None))
        costs[name] = [
            fit_runs,
            base_time + time.perf_counter() - start,
            eng.runs - prev + (plan.report["simulations"] if plan else 0),
        ]
    nominal = np.array([rig.motor])
    ordinary = bank.plain if bank else explain(eng, rig, [z], structured=False).plain
    for name, policy in [
        ("balance", "balance"),
        ("random", "random"),
        ("open", "fixed"),
        ("motor", "motor"),
        ("hardware", "hardware"),
        ("plain", "joint"),
        ("point", "point"),
        ("rigid", "nominal"),
        ("one", "one"),
    ]:
        start = time.perf_counter()
        prev = eng.runs
        structured = name not in {"plain", "point", "rigid"}
        models = bank.models if structured and plan is not None else ordinary[:8]
        if name == "point":
            models = ordinary[:1]
        if name == "rigid":
            models = nominal
        p = solve(
            rig,
            models,
            worlds=len(models),
            budget=BUDGET,
            installed=Program((), rig.gains, z.command),
            policy=policy,
            engine=eng,
        )
        if p.report["action"] == "stop":
            choice = record(None)
        else:
            *_, ratios = evaluate(eng, rig, models, [p.program], refine=2)
            choice = (
                record(p.program, 1.0, round(float(ratios.max()), 6))
                if ratios.max() <= 1.0 + 1e-8
                else record(None)
            )
        path(name, choice)
        costs[name] = [
            fit_runs if structured else 0 if name == "rigid" else 624,
            time.perf_counter() - start,
            eng.runs - prev,
        ]
    return {
        "input": digest(item),
        "programs": records,
        "paths": paths,
        "costs": costs,
        "issue": session.issue,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    for path in sorted(args.folder.glob("*.json")):
        out = path.with_suffix(".plan")
        if out.exists():
            require(
                json.loads(zlib.decompress(out.read_bytes()))["input"]
                == digest(json.loads(path.read_bytes())),
                "stale proposal",
            )
            continue
        result = file(json.loads(path.read_bytes()))
        data = zlib.compress(encode(result), 9)
        with out.open("xb") as dst:
            dst.write(data)
        print(path.stem, len(data), flush=True)
