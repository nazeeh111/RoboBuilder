"""Disclosed development fixture. File a program before comparing independent executions."""

from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np

from checks.joint.world import World, watch
from forge.io import ROOT, digest, read, require, save
from forge.joint.design import Program, initial
from forge.joint.session import Rig, analyze, audit, parse_trace, trace_csv
from forge.joint.task import RAD

DIR = ROOT / "examples/joint"
PILOT = ROOT / "study/joint/pilot.json"
LOADS = {"lift": (0.0, 0.08, 0.14, 0.20), "press": (0.0, 0.08, 0.2, 0.31)}


def task(name):
    r = Rig.parse(read(DIR / (name + ".json")))
    return r, parse_trace(r, (DIR / "stall.csv").read_text())


def configure():
    require(not DIR.exists(), "already configured")
    d = read(ROOT / "examples/hoist.json")
    d["servo"]["readback_100hz"] = True
    d["fixture"]["bridge"] = {"cost": 2, "axle_end_mm": 20, "moving_extra_g": 1.5}
    for name in LOADS:
        d["workpiece"] = {
            "onset_deg": [49, 59],
            "max_Nm": 0.2 if name == "lift" else 0.32,
            "gauge_error_Nm": 0.006,
            "full_read_cost": 2,
            "miss_cost": 40,
        }
        save(DIR / (name + ".json"), d)
    rig = Rig.parse(d)
    program = initial(rig)
    _, y = watch(rig, program, world(0.0), "box")
    samples = y[::10, 0] + np.random.default_rng(239).normal(0, 0.004, len(program.command))
    (DIR / "stall.csv").write_text(trace_csv(rig, program.command, samples))


def world(strength):
    base = World(**read(PILOT)["world"])
    return replace(
        base,
        kind=2 if strength else 0,
        finger_rad=53.0 * RAD + 0.139,
        gate_k=strength / (28.0 * RAD),
        reader_bias=0.002,
        reader_quantum=0.002,
    )


def gauge(angle, strength):
    return {"angle_deg": angle, "Nm": round(strength * max(0.0, angle - 53.0) / 28.0, 6)}


def plan():
    signed = {}
    for name, loads in LOADS.items():
        rig, z = task(name)
        session = analyze(rig, z)
        first = session.choose()
        print(name, first.action, first.inquiry, flush=True)
        report = {"first": first.action, "programs": {}, "answers": {}}
        for load in loads:
            answer = gauge(first.inquiry["read_deg"], load) if first.action == "measure" else None
            d = session.choose(reading=answer)
            d, _cert = audit(session.engine, rig, session.bank, session.proposal, d)
            p = d.program(session.proposal)
            print(name, load, answer, d.action, p.eyes if p else d.refusal, flush=True)
            report["answers"][str(load)] = answer
            report["programs"][str(load)] = p.record() if p else None
        signed[name] = report
    return signed


def replay(engine, signed):
    data = {}
    for name, row in signed.items():
        r, _ = task(name)
        data[name] = {}
        origin = None
        for key, record in row["programs"].items():
            w = world(float(key))
            grade, y = watch(r, initial(r), w, engine)
            if origin is None:
                origin = y[:, 0]
            require(
                np.max(abs(origin - y[:, 0])) < 1.0e-5 and not grade["passed"] and not grade["touched"],
                "different opening observation",
            )
            result = {"before": grade, "old": np.rad2deg(y[::10, 0]).round(5).tolist()}
            if record:
                p = Program.restore(record)
                grade, x = watch(r, p, w, engine)
                fine, _ = watch(r, p, w, engine, 20)
                print(
                    engine,
                    name,
                    key,
                    grade["passed"],
                    grade["failures"],
                    grade["hold_deg"],
                    "fine",
                    fine["passed"],
                    flush=True,
                )
                result.update(
                    after=grade,
                    fine=fine,
                    angle=np.rad2deg(x[::10, 0]).round(5).tolist(),
                    sent=np.rad2deg(x[::10, 9]).round(5).tolist(),
                    push=np.rad2deg(x[::10, 4]).round(5).tolist(),
                )
            data[name][key] = result
    return {"programs": digest(signed), "engine": engine, "results": data}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("configure", "plan", "box", "mj"))
    p.add_argument("--signed", type=Path, default=ROOT / "study/joint/cell.json")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.mode == "configure":
        configure()
    else:
        require(a.out and not a.out.exists(), "use a fresh output")
        save(a.out, plan() if a.mode == "plan" else replay(a.mode, read(a.signed)))
