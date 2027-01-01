"""Construct reserved machines, publish only blind inputs, file every response before grading."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

from checks.joint.world import World, watch
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.joint.design import initial
from forge.joint.session import Rig, trace_csv
from forge.joint.task import RAD

HERE = ROOT / "study/joint"
MODULES = ["__init__", "choice", "design", "dynamics", "evidence", "hardware", "identify", "limits", "response", "session", "task"]
SOURCES = [
    "forge/__init__.py",
    "forge/io.py",
    "native/joint.cpp",
    "native/feedback.cpp",
    "checks/joint/file_plans.py",
] + [f"forge/joint/{n}.py" for n in MODULES]
FAMILIES = ("short", "high", "left", "damaged", "compliant", "offset")


def make(seed, family, j):
    # These draws fix one entire machine. Replicas share the opening motion.
    rng = np.random.default_rng([seed, FAMILIES.index(family), j])
    uniform = rng.uniform
    task = read(ROOT / "examples/joint/lift.json")
    tool = family in FAMILIES[:4]
    side = -1 if family == "left" or (not tool and j % 2) else 1
    length = int(rng.integers(106, 141) if family == "short" else rng.integers(163, 208))
    bar = int(rng.integers(42, 98))
    mass = int(rng.integers(265, 415))
    reach = length + int(rng.integers(-8, 21))
    task["link"].update(
        arm_mm=length,
        arm_g=bar,
        load_radius_mm=reach,
        load_g=mass,
        load_inertia_kg_m2=round(float(uniform(0.00005, 0.00018)), 6),
    )
    G = 9.81 * (bar * length * 0.5 + mass * reach) * 1.0e-6
    cap = G * uniform(0.56, 0.75) if tool else G * uniform(0.74, 1.34)
    servo = task["servo"]
    servo.update(
        travel_deg=[-144, 144],
        command_deg=[-156, 156],
        slew_deg_s=int(rng.integers(298, 473)),
        initial_gains=[float(uniform(2.7, 4.4)), 0.19],
        kp=[2.5, float(uniform(8.0, 12.0))],
        kd=[0.08, 0.69],
    )
    nominal = servo["nominal"]
    nominal.update(
        drive_limit_Nm=cap, breakaway_Nm=0.04 * G, viscous=0.05 * G, rotor_kg_m2=0.001 * (length / 160) ** 2
    )
    fixture = task["fixture"]
    fixture.update(
        width_mm=int(rng.integers(178, 252)),
        height_mm=int(rng.integers(191, 268)),
        pickup_mm=[24, min(124, length - 18)],
        pitch_mm=2 + j % 2,
    )
    if j == 2:
        del fixture["bridge"]
    if j == 3:
        fixture["kits"] = 1
    for part in task["parts"]:
        part["N_per_m"] = round(part["N_per_m"] * uniform(0.80, 1.28), 1)
        part["free_mm"] += int(rng.integers(-6, 8))
        part["code"] = "S" + str(part["code"][1:])
    target = int(rng.integers(94, 108) if family == "high" else rng.integers(72, 90))
    end = float(rng.integers(96, 153)) * 0.01
    task["motion_s_deg"] = [
        [0.0, 0.0],
        [0.18, 0.0],
        [round(end, 2), side * target],
        [round(end + 0.70, 2), side * target],
    ]
    if not tool:
        del task["workpiece"]
        task["motion_s_deg"].insert(2, [0.52, side * int(rng.integers(15, 40))])
    else:
        task["workpiece"].update(
            onset_deg=[side * 55, side * 63],
            max_Nm=round(float(G * uniform(0.30, 0.68)), 4),
            full_read_cost=(0.6, 1.0, 2.0, 3.0, 4.0, 5.0)[j],
        )
    rig = Rig.parse(task)
    severe = family == "damaged"
    p = np.array(rig.motor)
    p[[0, 1, 2, 3, 4, 5, 6, 9]] *= uniform(
        [0.8, 0.8, 0.78, 0.79, 0.6, 0.65, 0.55, 0.4], [1.32, 1.21, 1.15, 1.0, 1.4, 1.56, 1.47, 1.44]
    )
    p[10] = uniform(-0.014, 0.014)
    p[11] = uniform(-0.009, 0.009)
    if severe:
        p[6] *= 1.65
        p[3] *= 0.77
    kind = 1 if family == "compliant" else 3 if family == "offset" else 0
    w = World(
        tuple(p.tolist()),
        kind=kind,
        eccentric=float(uniform(-0.05, 0.05)),
        wrist_k=float(uniform(0.9, 4.8)),
        wrist_d=float(uniform(0.02, 0.12)),
        mass_scale=float(uniform(0.92, 1.12)),
        bar_scale=float(uniform(0.97, 1.03)),
        contact_mu=float(uniform(0.13, 0.95)),
        restitution=float(uniform(0.015, 0.44)),
        gate_d=float(uniform(0.001, 0.028)),
        play=float(uniform(0.001, 0.017 if severe else 0.009)),
        rise=float(uniform(0.003, 0.02 if severe else 0.009)),
        sag=float(uniform(0.19, 0.36) if severe else uniform(0.04, 0.15)),
        breakaway=float(uniform(0.03, 0.6)),
        asymmetry=float(uniform(-0.25, 0.25)),
        stiffness=float(uniform(0.93, 1.07)),
        tolerance=tuple(uniform(-0.00042, 0.00042, 4).tolist()),
        reader_bias=float(uniform(-0.005, 0.005)),
        reader_quantum=0.003,
    )
    _, y = watch(rig, initial(rig), w, "box")
    measured = y[::10, 0] + rng.normal(0, 0.004, len(rig.time))
    measured[(rng.random(len(measured)) < 0.04) & (rig.time > 0.05)] = np.nan
    data = {"task": task, "trace": trace_csv(rig, initial(rig).command, measured)}
    tests = []
    if tool:
        c = rig.contact
        onset = float(uniform(55, 63))
        gap = 2 * np.arcsin(0.017 / (2 * 0.79 * rig.link.bar))
        for fraction in (0.0, uniform(0.14, 0.36), uniform(0.46, 0.68), uniform(0.84, 1.0)):
            torque = c.rated * fraction
            newer = (
                replace(
                    w, kind=2, finger_rad=side * (onset * RAD + gap), gate_k=torque / ((target - onset) * RAD)
                )
                if torque
                else w
            )
            tests.append(
                {
                    "world": newer.record(),
                    "torque": torque,
                    "onset": side * onset,
                    "error": float(uniform(-c.precision, c.precision)),
                }
            )
    else:
        tests.append({"world": w.record(), "torque": 0.0, "onset": 0.0, "error": 0.0})
    return data, {"family": family, "tests": tests}


def draw(folder, seed):
    folder.mkdir(parents=True, exist_ok=False)
    public = folder / "inputs"
    private = {}
    for f in FAMILIES:
        for j in range(6):
            d, s = make(seed, f, j)
            k = digest(d)[:16]
            require(k not in private, "duplicate drawing")
            save(public / f"{k}.json", d)
            private[k] = s
    save(folder / "sealed.json", {"seed": seed, "cases": private})
    print("Witness", sha(folder / "sealed.json"), flush=True)


def plan(folder, workers):
    require(1 <= workers <= 8, "workers")
    stage = folder / "planning"
    stage.mkdir(exist_ok=True)
    for path in SOURCES:
        target = stage / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            require(sha(target) == sha(ROOT / path), "planner changed")
        else:
            shutil.copyfile(ROOT / path, target)
    # Copy only anonymous observations. The batch command receives no seed, label or evaluator path.
    batches = [stage / f"batch{i}" for i in range(workers)]
    for path in batches:
        path.mkdir(exist_ok=True)
    for i, src in enumerate(sorted((folder / "inputs").glob("*.json"))):
        dst = batches[i % workers] / src.name
        if not dst.exists():
            shutil.copyfile(src, dst)
        require(sha(dst) == sha(src), "input changed")

    def run(batch):
        subprocess.run([sys.executable, "-m", "checks.joint.file_plans", batch.name], cwd=stage, check=True)

    with ThreadPoolExecutor(workers) as executor:
        list(executor.map(run, batches))
    pack = {}
    times = {}
    for file in sorted(stage.glob("batch*/*.plan")):
        d = json.loads(zlib.decompress(file.read_bytes()))
        name = file.stem
        times[name] = d.pop("costs")
        require(name not in pack and d["input"].startswith(name), "manifest mismatch")
        pack[name] = {"input": read(file.with_suffix(".json")), "plan": d}
    require(len(pack) == len(FAMILIES) * 6, "missing plans")
    path = folder / "Plans.zip"
    with ZipFile(path, "x") as z:
        for key, data in sorted(pack.items()):
            z.writestr(ZipInfo(key + ".json"), encode(data), compress_type=ZIP_DEFLATED, compresslevel=9)
    save(folder / "work.json", times)
    print("filed", sha(path))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["draw", "plan"])
    p.add_argument("folder", type=Path)
    p.add_argument("--seed", type=int)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    if a.stage == "draw":
        require(a.seed is not None, "provide seed")
        draw(a.folder, a.seed)
    else:
        plan(a.folder, a.workers)
