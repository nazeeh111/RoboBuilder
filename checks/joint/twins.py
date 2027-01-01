"""Adversarial example discovered after the original demonstration. Same gauge and initial trace."""

from __future__ import annotations

import argparse
from dataclasses import replace

import numpy as np

from checks.joint.cell import task, world
from checks.joint.world import watch
from forge.io import ROOT, digest, read, require, save
from forge.joint.challenge import check
from forge.joint.design import Program, evaluate
from forge.joint.evidence import predicted
from forge.joint.session import analyze
from forge.joint.task import RAD

HERE = ROOT / "study/joint"


def alternative():
    rig, z = task("press")
    s = analyze(rig, z)
    row = read(HERE / "cell.json")["press"]
    answer = row["answers"]["0.2"]
    d = s.choose(reading=answer)
    audit = check(s, d)
    new = audit.decision.program(s.proposal)
    require(new and len(new.eyes) == 2 and "rejected" in audit.report, "lost counterexample")
    return s, audit, {"before": row["programs"]["0.2"], "after": new.record(), "reading": answer}


def replay(engine, plans):
    rig, _ = task("press")
    arr = []
    first = None
    from forge.joint.design import initial

    for name in ("before", "after"):
        for onset in (53, 59):
            # Choose two realisations that yield the *same* noiseless spring torque.
            torque = plans["reading"]["Nm"] * (81 - onset) / (65 - onset)
            w = replace(world(torque), finger_rad=onset * RAD + 0.139, gate_k=torque / ((81 - onset) * RAD))
            before, opening = watch(rig, initial(rig), w, engine)
            if first is None:
                first = opening[:, 0]
            require(
                np.max(abs(first - opening[:, 0])) < 1.0e-6 and not before["touched"],
                "first trace distinguishes",
            )
            p = Program.restore(plans[name])
            grade, y = watch(rig, p, w, engine)
            fine, _ = watch(rig, p, w, engine, 20)
            print(
                engine,
                name,
                onset,
                grade["hold_deg"],
                fine["hold_deg"],
                grade["passed"],
                fine["passed"],
                flush=True,
            )

            def deg(x):
                return np.rad2deg(x[::10]).round(5).tolist()

            arr.append(
                {
                    "before": before,
                    "old": deg(first),
                    "after": grade,
                    "fine": fine,
                    "angle": deg(y[:, 0]),
                    "sent": deg(y[:, 9]),
                    "push": deg(y[:, 4]),
                    "onset": onset,
                    "load": torque,
                }
            )
    return {"engine": engine, "programs": digest(plans), "results": arr}


def exhibit(press):
    s, review, current = alternative()
    plans = read(HERE / "twins.json")
    tests = {k: read(HERE / f"twins-{k}.json") for k in ("box", "mj")}
    require(
        all(v["programs"] == digest(plans) and k == v["engine"] for k, v in tests.items()), "changed test"
    )
    models = review.models
    prior = predicted(s.engine, s.rig, models, s.z)
    trials = []
    for j, name in enumerate(("before", "after")):
        p = Program.restore(plans[name])
        require(
            np.allclose(current[name]["setpoint_rad"], p.command, atol=1.0e-7, rtol=0)
            and current[name]["eyes"] == plans[name]["eyes"]
            and current[name]["kp"] == plans[name]["kp"]
            and abs(current[name]["kd"] - plans[name]["kd"]) < 1.0e-7
            and current[name].get("trim_per_s") == plans[name].get("trim_per_s"),
            "different design",
        )
        _, q, _, _ = evaluate(s.engine, s.rig, models, [p], refine=2)
        for i in (2 * j, 2 * j + 1):
            result = {k: v["results"][i] for k, v in tests.items()}
            trials.append(
                dict(
                    load=result["box"]["load"],
                    onset=result["box"]["onset"],
                    reading=plans["reading"],
                    program=plans[name],
                    cost=s.rig.price(p.eyes),
                    active=list(range(len(models))),
                    pred=np.rad2deg(q[0]).round(4).tolist(),
                    **result,
                )
            )
    return dict(
        press,
        prior=np.rad2deg(prior).round(4).tolist(),
        laws=[f"{d['response']} · {d['contact_deg']:.1f}° · {d['Nm']:.3f} N·m" for d in review.tests],
        trials=trials,
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("action", choices=("file", "box", "mj"))
    mode = a.parse_args().action
    file = HERE / "twins.json"
    if mode == "file":
        require(not file.exists(), "already filed")
        _, _, plans = alternative()
        save(file, plans)
    else:
        value = replay(mode, read(file))
        if mode == "box":
            target = HERE / "twins-box.json"
            if target.exists():
                require(read(target) == value, "different replay")
            else:
                save(target, value)
        else:
            from checks.motion.records import emit

            emit("twin", value)
