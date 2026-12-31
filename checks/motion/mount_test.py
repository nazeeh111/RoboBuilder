"""Paired manipulations on two M drives with a previously frozen bare side sensor."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from checks.containment import accepted, measure
from checks.motion import beam_test
from checks.motion.beam_test import BOUNDS, Camera, Process, build, packed, witness
from checks.motion.brake import shuffled
from checks.motion.records import emit
from checks.motion.slope_gate import CHALLENGES
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.bare_frame import DEADLINE, INITIAL, WHEELS
from forge.repair.beam import LAST, decide
from forge.repair.chassis import HERE
from forge.repair.mount import FRAMES, SMALL, choices, release, setup, window
from forge.repair.mount_parts import design, inventory_check, token
from robobuilder.core.obstacles import final_ramp_geometry

ANGLES = (185, 212, 232, 268, 292, 328)
FIRST = HERE / "mount-first.json"
RETRY = HERE / "mount-retry.json"
REFERENCE = HERE / "mount-reference.json"
SOURCES = (
    "study/motion/MOUNT_PLAN.md",
    "forge/repair/mount_parts.py",
    "forge/repair/mount.py",
    "forge/repair/wheels.py",
    "forge/repair/chassis.py",
    "checks/motion/mount_worker.py",
    "checks/motion/mount_test.py",
    "study/motion/qualification.json",
    "study/motion/wheels.json",
)


def make_item(s, frame, index, values):
    g = final_ramp_geometry(s / 10)
    return {
        "frame": frame,
        "span_mm": FRAMES[frame],
        "angle": s / 10,
        "index": index,
        "mirrored": bool(index % 2),
        "actual": g["slope_deg"],
        "height_mm": round(1000 * g["rise_m"], 3),
        "crest_mm": round(1000 * g["plateau_x_m"], 3),
        "first": list(values[::2]),
        "retry": list(values[1::2]),
    }


def plan():
    items = {}
    for a in ANGLES:
        for i, v in enumerate(shuffled(6, "mount-v1/" + str(a), [b for b in BOUNDS for _ in range(2)])):
            for frame in FRAMES:
                items[f"{a}/{i:02d}/{frame}"] = make_item(a, frame, i, v)
    return items


def freeze():
    return {
        "sources": {p: sha(ROOT / p) for p in SOURCES},
        "sensor_study": beam_test.freeze(),
        "settings": digest(plan()),
        "physical_trials": 0,
        "physical_result": None,
    }


def calibration(item, stage, frame):
    # Both twin assemblies put the right wheels at Y = -50 mm.
    return beam_test.config({**item, "frame": "D112", "span_mm": FRAMES[frame]}, stage)["bare"]


def batches(stage):
    if stage == "reference":
        return ("other",)
    return ANGLES if stage == "first" else tuple(10 * a + i for a in ANGLES for i in (0, 1))


def cases(stage, job):
    if stage == "reference":
        result = {}
        for frame in FRAMES:
            for t in SMALL:
                for variant, shift in CHALLENGES.items():
                    v = [v for x in (*shift, 0.0, 0.0, 0.0, 1.2, 40.0) for v in (x, x)]
                    result[f"{frame}/{t}/{variant}"] = make_item(300, frame, 0, v)
        return result
    require(job in batches(stage), "wrong job")
    return {k: v for k, v in plan().items() if beam_test.belongs(stage, job, v)}


class Optical(Process):
    def __init__(self, patch):
        self.temp = tempfile.TemporaryDirectory()
        tmp = Path(self.temp.name)
        shutil.copyfile(Path(__file__).with_name("mount_worker.py"), tmp / "mount_worker.py")
        shutil.copyfile(ROOT / "forge/repair/beam.py", tmp / "beam.py")
        self.p = subprocess.Popen(
            [
                sys.executable,
                "-ISBu",
                "-c",
                "import sys; sys.path.insert(0,'.'); from mount_worker import main; main()",
            ],
            cwd=tmp,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.p.stdin.write(json.dumps(patch, allow_nan=False).encode() + b"\n")
        self.p.stdin.flush()
        self.series = []
        self.choice = None


class Stream:
    """Only clock and image samples can schedule the brake."""

    def __init__(self, sim, item, stage, cal, small, fixed, keep=False):
        self.sim = sim
        self.camera = Camera(sim)
        self.camera.cam.distance = item[stage][6]
        sim.m.vis.global_.fovy = item[stage][7]
        self.client = Optical(window(cal, small))
        self.flip = item["mirrored"]
        self.small = small
        self.fixed = fixed
        self.ms = fixed
        self.time = None
        self.frames = []
        self.keep = keep
        self.times = []
        self.positions = []
        self.i = 0

    def append(self, pose):
        t = pose["t"]
        if t < 0:
            return
        if t >= 0.01 * len(self.times) - 0.0001:
            self.times.append(t)
            self.positions.append([pose["parts"][k][0] for k in WHEELS["D112"]])
        if t < self.i * 0.125 - 0.0001 or self.i >= (80 if self.keep else LAST + 1):
            return
        if self.client.choice and not self.keep:
            return
        require(abs(t - self.i * 0.125) < 0.001, "camera clock missed")
        self.i += 1
        self.camera.renderer.update_scene(self.sim.d, camera=self.camera.cam)
        image = self.camera.renderer.render().copy()
        if self.flip:
            image = image[:, ::-1].copy()
        if self.keep:
            picture = image.copy()
            beam_test.label(picture)
            self.frames.append(picture)
        if self.client.choice is None:
            event = self.client.observe(image)
            if event is None:
                return
            self.time = round(float(t), 6)
            if self.fixed is None:
                self.ms = release(event, self.small)
                if self.ms is not None:
                    require(self.ms / 1000 - t >= 0.124 and self.sim._fired == {0}, "late command")
                    self.sim.design.motor_program[-1]["t"] = self.ms / 1000

    def close(self):
        self.client.close()
        self.camera.close()


def read_event(samples):
    e = decide(samples)
    return {k: e[k] for k in ("frame", "reason")}


def trial(home, item, stage, action, ref=None, film=None):
    if action is None:
        return {"omitted": True, "held": False}, None
    frame, small, level, fixed = (item["frame"], True, 7, ref) if ref else setup(item["frame"], action)
    _, path = design(frame, small, level, fixed or DEADLINE, home / "start")
    sim = build(path, item, stage)
    stream = Stream(sim, item, stage, calibration(item, stage, frame), small, fixed, film is not None)
    sim.record = stream
    try:
        r = sim.run(t_max=10.0, stop_on_result=False, fps=200)
    finally:
        stream.close()
    event = read_event(stream.client.series)
    require(
        (event == stream.client.choice or (stream.client.choice is None and event["reason"] == "incomplete"))
        and len(stream.client.series) == event["frame"] + 1,
        "camera mismatch",
    )
    ms = stream.ms
    require(ms == (fixed or release(event, small)), "different clock")
    _, final = design(frame, small, level, ms or DEADLINE, home / "final")
    require(sim.design.motor_program == read(final)["motor_program"], "wrong controller")
    brakes = {e.split(":")[0]: float(t) for t, e in r["events"] if e.endswith(": brake")}
    aliases = {"front_motor": "motor_f", "rear_motor": "motor_r"}
    mapped = {aliases[k]: v for k, v in brakes.items()}
    complete = not r["diverged"] and r["t_end"] >= 9.999
    times, points = np.array(stream.times), np.array(stream.positions)
    goal = r.get("reached_goal_s")
    m = (
        measure(points, times, goal, item["crest_mm"] / 1000, item["height_mm"] / 1000, mapped)
        if complete
        else None
    )
    poses = None
    if m:
        idx = int(np.searchsorted(times, goal - 1e-6))
        poses = witness(times[idx : idx + 501], points[idx : idx + 501])
    row = {
        "frame": frame,
        "small": small,
        "level": level,
        "ms": ms,
        "key": token(frame, small, level, ms or DEADLINE),
        "design_sha256": sha(final),
        "event": event,
        "observed_s": stream.time,
        "patches": stream.client.series,
        "complete": bool(complete),
        "diverged": bool(r["diverged"]),
        "end_s": r["t_end"],
        "failure": r.get("failure"),
        "goal_s": goal,
        "brakes": brakes,
        "window": m,
        "crossed": bool(r.get("crossed") or r.get("passed")),
        "separation_s": next((t for t, e in r["events"] if e.startswith("stud released")), None),
    }
    row["held"] = bool(ms and complete and accepted(row))
    if film is not None:
        beam_test.record_movie(film, stream.frames)
    return row, poses


def run(stage, job, home):
    data = {"lock": freeze(), "programs": inventory_check(home / "catalogue"), "runs": {}}
    samples = {}
    if stage == "retry":
        require(
            subprocess.check_output(["git", "show", "HEAD:study/motion/mount-first.json"], cwd=ROOT)
            == FIRST.read_bytes(),
            "commit first-film actions before testing",
        )
        first = read(FIRST)
        require(first["lock"] == freeze() and first["programs"] == data["programs"], "changed settings")
        data["first_sha256"] = sha(FIRST)
    for key, item in cases(stage, job).items():
        if stage == "retry":
            row = first["runs"][key]
            if row["held"]:
                continue
            acts = choices(item["frame"], read_event(row["patches"]))
            require(acts == row["actions"], "changed advice")
        else:
            acts = {"first": INITIAL}
        raw = {}
        cached = {}
        for name, action in acts.items():
            if action not in cached:
                r, obs = trial(
                    home / key / name,
                    item,
                    stage,
                    action,
                    int(key.split("/")[1]) if stage == "reference" else None,
                )
                if obs is not None:
                    h = hashlib.sha256(obs).hexdigest()
                    samples[h] = packed(obs)
                    r["poses"] = h
                cached[action] = r
            raw[name] = cached[action]
        if stage == "first":
            raw["first"]["actions"] = choices(item["frame"], raw["first"]["event"])
        data["runs"][key] = raw if stage == "retry" else raw["first"]
        print("MEASURE", stage, key, len(samples), flush=True)
    save(home / "runs.json", data)
    save(home / "samples.json", samples)
    emit("mount-" + stage, data)
    emit("wheels-" + stage, samples)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("first", "retry", "reference"))
    p.add_argument("--job", type=int)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    run(a.stage, a.job, a.out or ROOT / "out" / ("mount-" + a.stage) / str(a.job))
