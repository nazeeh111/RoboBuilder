"""A bounded preloaded brake against the matched restart, with pixels isolated from the evaluator."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np

from checks.containment import WHEELS, accepted, measure
from checks.motion.beam_test import (
    BOUNDS,
    SOURCES,
    Camera,
    Process,
    belongs,
    build,
    config,
    label,
    packed,
    record_movie,
    witness,
)
from checks.motion.brake import shuffled
from checks.motion.mount_test import make_item
from checks.motion.preload_gate import AXLES, BASE, GATE, approved, machine, verify
from checks.motion.records import emit
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.chassis import HERE
from forge.repair.preload import Reader, choices, replay

ANGLES = (203, 248, 273, 297, 314, 336)
FIRST = HERE / "preload-first.json"
RETRY = HERE / "preload-retry.json"
ARMS = ("repeat", "early", "direct", "first", "live", "guard")
FILES = (
    *SOURCES,
    "checks/motion/mount_test.py",
    "checks/motion/passage_gate.py",
    "checks/motion/preload_gate.py",
    "checks/motion/preload_test.py",
    "checks/motion/preload_worker.py",
    "forge/repair/preload.py",
    "study/motion/PRELOAD_PLAN.md",
    "study/motion/preload-gate.json",
)


def settings():
    data = {}
    for angle in ANGLES:
        for i, v in enumerate(
            shuffled(6, "preload-v1/" + str(angle), [bound for b in BOUNDS for bound in (b, b)])
        ):
            # Draw exactly the same physical and camera parameters for both frames.
            fields = make_item(angle, "D112", i, v)
            for name, (f, r) in AXLES.items():
                data[f"{angle}/{i:02d}/{name}"] = {**fields, "frame": name, "span_mm": f - r}
    return data


def menus():
    gate = read(GATE)
    return {n: approved(gate, n) for n in AXLES}


def plan():
    admissible = {n for n, ts in menus().items() if BASE in ts}
    return {k: d for k, d in settings().items() if d["frame"] in admissible}


def freeze():
    return {
        "sources": {p: sha(ROOT / p) for p in FILES},
        "all": digest(settings()),
        "admitted": digest(plan()),
        "times": {n: list(v) for n, v in menus().items()},
        "physical_trials": 0,
        "physical_result": None,
    }


def inputs(item, stage, mode):
    return {"camera": config(item, stage)["bare"], "mode": mode, "times": list(menus()[item["frame"]])}


def unpack(observation, args):
    reader = Reader(args["camera"], args["times"], args["mode"])
    stride = len(reader.locations)
    count = observation["count"]
    require(type(count) is int and 0 <= count <= 25, "invalid number of frames")
    expected = count * stride
    decoder = zlib.decompressobj()
    raw = decoder.decompress(base64.b64decode(observation["raw"], validate=True), expected + 1)
    require(
        len(raw) == expected and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
        "bad recording length",
    )
    parts = [raw[j : j + stride] for j in range(0, len(raw), stride)]
    for chunk in parts:
        reader.push(chunk)
    event = reader.result or reader.finish("incomplete")
    require(event == observation["event"] and count == event["frame"] + 1, "incorrect prefix")
    return event, parts, reader.locations


class Isolated(Process):
    def __init__(self, params):
        self.temp = tempfile.TemporaryDirectory()
        folder = Path(self.temp.name)
        for file in ("beam.py", "preload.py"):
            shutil.copyfile(ROOT / "forge/repair" / file, folder / file)
        shutil.copyfile(Path(__file__).with_name("preload_worker.py"), folder / "preload_worker.py")
        self.p = subprocess.Popen(
            [
                sys.executable,
                "-ISBu",
                "-c",
                "import sys;sys.path.insert(0,'.');from preload_worker import main;main()",
            ],
            cwd=folder,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.p.stdin.write(json.dumps(params, allow_nan=False).encode() + b"\n")
        self.p.stdin.flush()
        self.choice = None
        self.series = []


class View:
    def __init__(self, sim, item, stage, mode, film=False):
        self.sim = sim
        self.mode = mode
        self.flip = item["mirrored"]
        self.times = []
        self.position = []
        self.step = 0
        self.issued = None
        self.frames = [] if film else None
        self.active = mode in ("live", "guard", "first")
        self.camera = None
        if self.active or film:
            self.camera = Camera(sim)
            self.camera.cam.distance = item[stage][6]
            sim.m.vis.global_.fovy = item[stage][7]
        if self.active:
            self.params = inputs(item, stage, mode)
            self.worker = Isolated(self.params)

    def append(self, pose):
        t = pose["t"]
        if t < 0:
            return
        if t >= 0.01 * len(self.times) - 0.0001:
            self.times.append(t)
            self.position.append([pose["parts"][k][0] for k in WHEELS])
        if not self.camera or t < self.step * 0.125 - 0.0001:
            return
        if self.frames is None and self.worker.choice is not None:
            return
        if self.step >= 80:
            return
        require(abs(t - self.step * 0.125) < 0.001, "camera clock missed")
        self.step += 1
        self.camera.renderer.update_scene(self.sim.d, camera=self.camera.cam)
        image = self.camera.renderer.render().copy()
        if self.flip:
            image = image[:, ::-1].copy()
        if self.frames is not None:
            snapshot = image.copy()
            label(snapshot)
            self.frames.append(snapshot)
        if self.active and self.worker.choice is None:
            e = self.worker.observe(image)
            if e and self.mode != "first" and e["advanced"]:
                ms = e["ms"]
                require(
                    ms in self.params["times"]
                    and t + 0.124 <= ms / 1000 < BASE / 1000
                    and self.sim._fired == {0}
                    and self.sim.design.motor_program[-1]["t"] == BASE / 1000,
                    "late or unqualified action",
                )
                self.sim.design.motor_program[-1]["t"] = ms / 1000
                self.issued = round(float(t), 6)

    def close(self):
        if self.camera:
            self.camera.close()
        if self.active:
            self.worker.close()

    def receipt(self):
        if not self.active:
            return None
        parts = [bytes.fromhex(h) for h in self.worker.series]
        e = replay(self.params["camera"], self.params["times"], self.mode, parts)
        require(
            self.worker.choice == e or (self.worker.choice is None and e["reason"] == "incomplete"),
            "live discrepancy",
        )
        return {
            "event": e,
            "count": len(parts),
            "raw": base64.b64encode(zlib.compress(b"".join(parts), 9)).decode(),
        }


def trial(home, item, stage, action, film=None):
    name = item["frame"]
    mode = "first" if stage == "first" else action if isinstance(action, str) else "fixed"
    initial = BASE if mode != "fixed" else action
    require(initial in menus()[name], "inadmissible schedule")
    _, src = machine(name, initial, home / "begin")
    sim = build(src, item, stage)
    sink = View(sim, item, stage, mode, film is not None)
    sim.record = sink
    try:
        result = sim.run(t_max=10.0, fps=200, stop_on_result=False)
    finally:
        sink.close()
    obs = sink.receipt()
    ms = obs["event"]["ms"] if mode in ("live", "guard") else initial
    _, path = machine(name, ms, home / "after")
    require(
        sim.design.motor_program == read(path)["motor_program"] and ms in menus()[name],
        "wrong active program",
    )
    if film:
        record_movie(film, sink.frames)
    complete = bool(not result["diverged"] and result["t_end"] >= 9.999)
    goal = result.get("reached_goal_s")
    brakes = {e.split(":")[0]: float(t) for t, e in result["events"] if e.endswith(": brake")}
    ts = np.asarray(sink.times)
    xyz = np.asarray(sink.position)
    w = (
        measure(xyz, ts, goal, item["crest_mm"] / 1000, item["height_mm"] / 1000, brakes)
        if complete
        else None
    )
    evidence = None
    if w:
        start = int(np.searchsorted(ts, goal - 1e-6))
        evidence = witness(ts[start : start + 501], xyz[start : start + 501])
    row = {
        "ms": ms,
        "design_sha256": sha(path),
        "initial_ms": initial,
        "change_s": sink.issued,
        "sensor": obs,
        "complete": complete,
        "end_s": result["t_end"],
        "diverged": bool(result["diverged"]),
        "crossed": bool(result.get("crossed") or result.get("passed")),
        "failure": result.get("failure"),
        "window": w,
        "goal_s": goal,
        "brakes": brakes,
    }
    row["held"] = bool(complete and accepted(row))
    return row, evidence


def jobs(stage):
    return ANGLES if stage == "first" else tuple(10 * a + i for a in ANGLES for i in (0, 1))


def run(stage, job, home):
    require(job in jobs(stage), "unregistered job")
    store = {"lock": freeze(), "programs": verify(read(GATE), full=False), "runs": {}}
    saved = {}
    if stage == "retry":
        require(
            subprocess.check_output(["git", "show", "HEAD:study/motion/preload-first.json"], cwd=ROOT)
            == FIRST.read_bytes(),
            "first decisions must be committed",
        )
        starts = read(FIRST)
        require(starts["lock"] == store["lock"] and starts["programs"] == store["programs"], "changed lock")
        store["first_sha256"] = sha(FIRST)
    for key, item in plan().items():
        if not belongs(stage, job, item):
            continue
        if stage == "retry":
            first = starts["runs"][key]
            if first["held"]:
                continue
            event, _, _ = unpack(first["sensor"], inputs(item, "first", "first"))
            actions = choices(menus()[item["frame"]], event)
            require(actions == first["actions"], "incorrect request")
        else:
            actions = {"first": BASE}
        cache = {}
        out = {}
        for name, a in actions.items():
            if a not in cache:
                r, evidence = trial(home / key / name, item, stage, a)
                if evidence is not None:
                    token = hashlib.sha256(evidence).hexdigest()
                    saved[token] = packed(evidence)
                    r["poses"] = token
                cache[a] = r
            out[name] = cache[a]
        if stage == "first":
            out = out["first"]
            out["actions"] = choices(menus()[item["frame"]], out["sensor"]["event"])
        store["runs"][key] = out
        print("MEASURE", stage, key, len(saved), flush=True)
    save(home / "record.json", store)
    save(home / "poses.json", saved)
    emit("preload-" + stage, store)
    emit("support-" + stage, saved)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["first", "retry"])
    p.add_argument("--job", type=int, required=True)
    args = p.parse_args()
    run(args.stage, args.job, ROOT / "out" / ("preload-" + args.stage) / str(args.job))
