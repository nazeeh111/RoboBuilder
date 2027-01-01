"""One disclosed development case with fixed disturbances. Fresh solver replay only."""

from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

import numpy as np

from checks.joint.world import World, watch
from forge.io import ROOT, read, require, save
from forge.joint.design import Engine, Program, Rig, evaluate, initial, solve
from forge.joint.identify import Observation, fit
from forge.joint.task import STEP


def sample():
    rig = Rig.parse(read(ROOT / "examples/hoist.json"))
    stock = initial(rig)
    p = np.array(rig.motor)
    p[[0, 1, 3, 4, 5, 6]] *= [1.1, 0.92, 0.86, 0.78, 1.15, 1.4]
    p[10] = 0.003
    world = World(tuple(p))
    eng = Engine()
    _, q, _, _ = evaluate(eng, rig, p[None, :], [stock])
    noise = np.random.default_rng(4).normal(0, 0.003, len(q[0, 0]))
    z = Observation(rig.link, rig.gains, stock.command, q[0, 0] + noise, STEP)
    ensemble = fit(eng, [z], rig.motor)
    plan = solve(rig, ensemble.models, engine=eng)
    return {
        "program": plan.program.record(),
        "samples_rad": z.position.tolist(),
        "limits": plan.report["limits"],
        "estimated": ensemble.models.tolist(),
        "world": world.record(),
    }


def replay(sample, engine):
    rig = Rig.parse(read(ROOT / "examples/hoist.json"))
    plan = Program.restore(sample["program"])
    w = World(**sample["world"])
    result = {}
    for phase, p in (("before", initial(rig)), ("after", plan)):
        for steps in (10, 20):
            grade, q = watch(rig, p, w, engine, steps)
            print(engine, phase, steps, grade, flush=True)
            result[f"{phase}_{steps}"] = {
                "grade": grade,
                "angles": np.rad2deg(q[::steps, 0]).round(5).tolist(),
            }
    for kind in (1, 2, 3):
        other = replace(w, kind=kind, eccentric=0.013, finger_rad=0.64)
        grade, _ = watch(rig, plan, other, engine)
        print("Smoke", engine, kind, grade)
        require(grade["touched"] == (kind == 2), "contact sensor check")
    require(
        all(
            result[f"after_{j}"]["grade"]["passed"] and not result[f"before_{j}"]["grade"]["passed"]
            for j in (10, 20)
        ),
        "pilot regression",
    )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("write", "box", "mj"))
    p.add_argument("input", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.mode == "write":
        require(not a.input.exists(), "existing input")
        save(a.input, sample())
    else:
        r = replay(read(a.input), a.mode)
        if a.out:
            require(not a.out.exists(), "existing result")
            save(a.out, r)
