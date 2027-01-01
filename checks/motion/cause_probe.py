"""Unmodified solver under separate assumptions. The acquisition process never loads a video or outcome."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import numpy as np

from checks.motion.records import emit
from forge.cause import CHECKS, GRID
from forge.evidence import REF, records
from forge.io import ROOT, STUDY, digest, read, require, save, sha

HERE = STUDY / "cause"
SETTINGS = ROOT / "robobuilder/sim/params/learned.json"
PARENT = "rope-l1-sonnet"
BODIES = ("original", "redesign")
PROBE = HERE / "nomination.json"
SEPARATE = HERE / "separate-inputs.json"
BENCHES = ("bridge", "seesaw", "bumps", "steps")
SOURCES = (
    "study/cause/PLAN.md",
    "forge/cause.py",
    "checks/motion/cause_probe.py",
    "robobuilder/sim/csim.py",
    "robobuilder/sim/params/learned.json",
    "robobuilder/core/obstacles.py",
    "robobuilder/sim/run.py",
    "examples/rope-retest.json",
    "reference_results/designs/sonnet-5.5/rope_L1/cross.json",
)
POWER = ("m_stall_nm", "l_stall_nm", "m_no_load_rad_s", "servo_torque_nm", "servo_w0_rad_s")


def lock():
    return {f: sha(ROOT / f) for f in SOURCES}


def source(body):
    require(body in BODIES, "unknown drive")
    return REF / records()[PARENT]["path"] if body == "original" else ROOT / "examples/rope-retest.json"


def design(body, program, home):
    """Only the program changes on the virtual combinations. Do not issue either one as a kit."""
    path = source(body)
    if body == program:
        return path
    data = read(path)
    candidate = read(source(program))["motor_program"]
    require(
        data["motor"] == "m_f" and all(c["motor"] == data["motor"] for c in candidate), "wrong motor name"
    )
    return save(home / body / program / "design.json", {**data, "motor_program": candidate})


def assumption(params, defaults, name, late=False):
    supply, drag, tension = GRID[name]
    values = dict(params)

    def scale(key, k):
        if k != 1:
            values[key] = float(values.get(key, getattr(defaults, key))) * k

    for k in POWER:
        scale(k, supply)
    scale("axle_fric_nm", drag)
    scale("cord_tension_n", tension)
    if late:
        values["program_late_s"] = float(values.get("program_late_s", 0)) + 0.05
    return values


class Axles:
    def __init__(self):
        self.samples = []

    def append(self, pose):
        if pose["t"] >= 0 and len(self.samples) < 84:
            self.samples.append(
                [
                    float(pose["t"]),
                    *[round(float(pose["parts"][k][0][0]) * 1000, 4) for k in ("hubax_r", "hubax_f")],
                ]
            )


def run(path, bench, level, rules, model, test):
    import mujoco

    from robobuilder import courses
    from robobuilder.core.obstacles import FINAL_SETTLE_S
    from robobuilder.sim.csim import CrossSim, Params
    from robobuilder.sim.run import load_params

    initial, src = load_params(str(SETTINGS))
    require(sha(src) == sha(SETTINGS) and mujoco.__version__ == "3.12.0", "different engine")
    params = assumption(initial, Params(), model, test == "late")
    result = {
        "design": sha(path),
        "setting": test,
        "model": model,
        "engine": mujoco.__version__,
        "parameters": {k: v for k, v in params.items() if k not in initial or initial[k] != v},
    }
    with courses.rules(**rules):
        s = CrossSim(str(path), bench, level, params)
        if test == "offset":
            s.world = {k: (pos + np.array([0.0, 0.001, 0.0]), q) for k, (pos, q) in s.world.items()}
            s._build()
        if bench == "rope":
            s.record = Axles()
        v = s.run(t_max=s.ob.time_limit_s + FINAL_SETTLE_S + 0.5, fps=12, stop_on_result=True)
        if bench == "rope":
            result.update(samples=s.record.samples)
        result.update(
            crossed=bool(v.get("crossed") or v.get("passed")) if not v["diverged"] else None,
            time_s=v.get("time_s"),
            max_progress=v.get("max_progress"),
            goal_s=v.get("reached_goal_s"),
            failure=v.get("failure"),
            end_s=v["t_end"],
            diverged=bool(v["diverged"]),
            commands=[[float(t), e] for t, e in v["events"] if e.startswith("m_f:")]
            if bench == "rope"
            else [],
        )
    print(
        "TRAJECTORY", bench, model, test, result["crossed"], result["time_s"], result["failure"], flush=True
    )
    return result


def grid(model):
    data = {"lock": lock(), "model": model, "runs": {}}
    with tempfile.TemporaryDirectory() as tmp:
        for body in BODIES:
            rules = records()[PARENT]["rules"] if body == "original" else {}
            for program in BODIES:
                path = design(body, program, Path(tmp))
                data["runs"][body + "/" + program] = {
                    k: run(path, "rope", 1, rules, model, k) for k in CHECKS
                }
    return data


def other(bench):
    # Only hashes, geometry and the original obstacle settings come from the reserved list.
    import subprocess

    for file in (SEPARATE, PROBE):
        require(
            subprocess.check_output(["git", "show", "HEAD:" + file.relative_to(ROOT).as_posix()], cwd=ROOT)
            == file.read_bytes(),
            "commit selection and cases before checking",
        )
    cases = read(SEPARATE)
    nomination = read(PROBE)
    model = nomination["probe"]
    require(
        model in GRID and model != "released" and nomination["selection_sha256"] == digest(cases),
        "unknown model or selection",
    )
    data = {"lock": lock(), "receipt": sha(PROBE), "bench": bench, "runs": {}}
    for name, row in cases.items():
        if row["bench"] != bench:
            continue
        d = records()[name]
        path = REF / d["path"]
        require(sha(path) == row["sha256"] and d["bench"] == bench and not d["specs"], "changed candidate")
        print("CHECK", name, flush=True)
        data["runs"][name] = {
            m: run(path, bench, d["level"], d["rules"], m, "plain") for m in ("released", model)
        }
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    q = p.add_mutually_exclusive_group(required=True)
    q.add_argument("--model", choices=GRID)
    q.add_argument("--bench", choices=BENCHES)
    args = p.parse_args()
    emit("cause" if args.model else "other", grid(args.model) if args.model else other(args.bench))
