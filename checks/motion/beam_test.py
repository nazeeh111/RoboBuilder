"""Bare-tyre and red marker cameras during live custom MuJoCo runs. No physical outputs."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np

from checks.containment import accepted, measure
from checks.motion.brake import shuffled
from checks.motion.clock_test import LIMITS
from checks.motion.landmark_test import build
from checks.motion.online import LOOK_X, Camera, record_movie
from checks.motion.records import emit
from checks.motion.slope_gate import draft as old_frame
from forge.assembly import sequence
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, digest, read, require, save, sha
from forge.lab import LABEL
from forge.repair.bare_frame import DEADLINE, FRAMES, INITIAL, WHEELS, robot
from forge.repair.beam import LAST, TIMES, adjacent, decide, red_event
from forge.repair.chassis import HERE
from forge.repair.kit import task
from robobuilder.core.obstacles import final_ramp_geometry

ANGLES = (195, 215, 238, 255, 285, 325)
BOUNDS = (*LIMITS, (-1.5, 1.5), (1.13, 1.40), (37, 45))
ARMS = ("repeat", "direct", "first", "bare", "red")
FIRST = HERE / "beam-first.json"
RETRY = HERE / "beam-retry.json"
WORKERS = {
    "bare": ("beam_worker.py",),
    "red": ("beam_red.py", "rgb_worker.py"),
}
SOURCES = (
    "forge/repair/beam.py",
    "forge/repair/bare_frame.py",
    "forge/repair/latch.py",
    "forge/assembly.py",
    "checks/motion/beam_test.py",
    "checks/motion/beam_red.py",
    "checks/motion/rgb_worker.py",
    "checks/motion/beam_worker.py",
    "checks/motion/online.py",
    "checks/motion/landmark_test.py",
    "checks/motion/clock_test.py",
    "checks/motion/brake.py",
    "checks/containment.py",
    "study/motion/BEAM_PLAN.md",
    "robobuilder/sim/params/learned.json",
)


def plan():
    items = {}
    for a in ANGLES:
        geo = final_ramp_geometry(a / 10)
        samples = shuffled(6, "bare-side-v1/" + str(a), [b for b in BOUNDS for _ in range(2)])
        for i, values in enumerate(samples):
            for name in FRAMES:
                items[f"{a}/{i:02d}/{name}"] = {
                    "frame": name,
                    "span_mm": FRAMES[name],
                    "angle": a / 10,
                    "index": i,
                    "mirrored": bool(i % 2),
                    "actual": geo["slope_deg"],
                    "height_mm": round(1000 * geo["rise_m"], 3),
                    "crest_mm": round(1000 * geo["plateau_x_m"], 3),
                    "first": list(values[::2]),
                    "retry": list(values[1::2]),
                }
    return items


def freeze():
    return {
        "sources": {p: sha(ROOT / p) for p in SOURCES},
        "settings": digest(plan()),
        "physical_trials": 0,
        "physical_success": None,
    }


def checked(home):
    designs = {}
    for name in FRAMES:
        _, p = robot(name, INITIAL, home / name / "start")
        body = read(p)["parts"]
        by_name = {v["name"]: v for v in body}
        require(
            by_name[WHEELS[name][0]]["pos_mm"][0] - by_name[WHEELS[name][2]]["pos_mm"][0] == FRAMES[name],
            "wrong span",
        )
        for t in (*TIMES, DEADLINE):
            b, path = robot(name, t, home / name / str(t))
            r = inspect(path, task())
            require(
                read(path)["parts"] == body
                and r["ok"]
                and not r["warnings"]
                and sum(r["bom"].values()) == 31,
                "invalid stock program",
            )
            if t == INITIAL:
                require(
                    len(screen(path, sequence(read(path), b.family, r))["placements"]) == 31,
                    "blocked insertion",
                )
            designs[f"{name}/{t}"] = sha(path)
    return designs


def config(item, stage):
    pixel, frac, vertical, distance, fov = item[stage][3:]
    span = item["span_mm"]
    y_near = -0.050 if item["frame"] == "D112" else -0.056
    nominal = 90 / math.tan(math.radians(fov / 2)) / (distance + y_near)
    scale = round(nominal * (1 + frac), 8)
    sign = -1 if item["mirrored"] else 1
    origin = round(159.5 - sign * LOOK_X * nominal + pixel, 8)
    # Same horizontal calibration as the marked view. The bare reader
    # receives only the two perturbed landing points and measured span.
    deck_y = round(89.5 + (0.16 - item["height_mm"] / 1000) * nominal + vertical, 5)
    crest = item["crest_mm"]

    def point(d):
        return [round(origin + sign * scale * (crest + d) / 1000, 5), deck_y]

    return {
        "bare": {"a": point(0), "b": point(352), "span_mm": span},
        "red": {
            "origin": origin,
            "pixels_per_m": scale,
            "mirrored": item["mirrored"],
            "crest_mm": crest,
            "span_mm": span,
        },
    }


class Process:
    def __init__(self, key, cal):
        self.temp = tempfile.TemporaryDirectory()
        tmp = Path(self.temp.name)
        for file in WORKERS[key]:
            shutil.copyfile(Path(__file__).with_name(file), tmp / file)
        for name in ("beam.py", "latch.py") if key == "red" else ("beam.py",):
            shutil.copyfile(ROOT / "forge/repair" / name, tmp / name)
        source = WORKERS[key][0].removesuffix(".py")
        self.p = subprocess.Popen(
            [
                sys.executable,
                "-ISBu",
                "-c",
                f"import sys; sys.path.insert(0,'.'); from {source} import main; main()",
            ],
            cwd=tmp,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.p.stdin.write(json.dumps(cal, allow_nan=False).encode() + b"\n")
        self.p.stdin.flush()
        self.series = []
        self.choice = None

    def observe(self, image):
        require(
            self.choice is None and image.shape == (180, 320, 3) and image.dtype == np.uint8,
            "post-decision image or wrong size",
        )
        self.p.stdin.write(image.tobytes())
        self.p.stdin.flush()
        line = self.p.stdout.readline()
        require(bool(line), "camera failed")
        data, self.choice = json.loads(line)
        self.series.append(data)
        return self.choice

    def close(self):
        self.p.stdin.close()
        code = self.p.wait(timeout=30)
        msg = self.p.stderr.read().decode()
        self.p.stdout.close()
        self.p.stderr.close()
        self.temp.cleanup()
        require(code == 0, "camera reader failed " + msg[-720:])


def label(img):
    img[:19, :46] = [16, 52, 53]
    for i, g in enumerate("SIM"):
        for j, line in enumerate(LABEL[g]):
            for a, on in enumerate(line):
                if on == "1":
                    img[5 + j * 2 : 7 + j * 2, 8 + 10 * i + a * 2 : 10 + 10 * i + a * 2] = [255] * 3


class Watch:
    def __init__(self, sim, item, stage, mode, keep):
        self.sim = sim
        self.keys = WHEELS.get(item["frame"], WHEELS["B88"])
        self.camera = Camera(sim)
        self.camera.cam.distance = item[stage][6]
        sim.m.vis.global_.fovy = item[stage][7]
        self.flip = item["mirrored"]
        self.mode = mode
        self.keep = keep
        self.frames = []
        self.next = 0
        self.position = []
        self.times = []
        self.reply = None
        self.observed = {}
        self.target = None
        self.distance = item["crest_mm"] + item["span_mm"] / 2 + 16
        self.clients = {k: Process(k, c) for k, c in config(item, stage).items()}

    def append(self, pose):
        t = pose["t"]
        if t < 0:
            return
        wheels = [pose["parts"][k][0] for k in self.keys]
        if t >= 0.01 * len(self.times) - 0.0001:
            self.times.append(t)
            self.position.append(wheels)
        if t < self.next * 0.125 - 0.0001 or self.next >= (80 if self.keep else LAST + 1):
            return
        require(abs(t - self.next * 0.125) < 0.001, "camera clock missed")
        i = self.next
        self.next += 1
        # Evaluator only. Never passed to either process or used for actuation.
        if self.target is None and i <= LAST and 500 * (wheels[0][0] + wheels[2][0]) >= self.distance:
            self.target = i
        for k in ("bare", "red"):
            client = self.clients[k]
            active = client.choice is None and i <= LAST
            if not active and not (self.keep and k == "bare"):
                continue
            if k == "bare":
                self.camera.renderer.update_scene(self.sim.d, camera=self.camera.cam)
                image = self.camera.renderer.render().copy()
            else:
                # Add the non-contact marker on a *separate* rendered view.
                image = self.camera.image({"parts": {"wheel_fr": (wheels[0],), "wheel_rr": (wheels[2],)}})
            if self.flip:
                image = image[:, ::-1].copy()
            if k == "bare" and self.keep:
                picture = image.copy()
                label(picture)
                self.frames.append(picture)
            if active and client.observe(image) is not None:
                self.observed[k] = round(float(t), 6)
                if self.mode == k and client.choice["ms"] is not None:
                    desired = client.choice["ms"]
                    require(
                        desired in TIMES and desired / 1000 >= t + 0.124 and self.sim._fired == {0},
                        "unsafe clock change",
                    )
                    self.sim.design.motor_program[-1]["t"] = desired / 1000
                    self.reply = desired

    def close(self):
        self.camera.close()
        for client in self.clients.values():
            client.close()


def options(e):
    return {"repeat": INITIAL, "direct": adjacent(e), "first": e["ms"], "bare": "bare", "red": "red"}


def witness(times, points):
    # Byte shuffle little-endian floats for lossless compression.
    return (
        np.column_stack([np.asarray(times), np.asarray(points).reshape(len(times), 12)])
        .astype("<f8")
        .tobytes()
    )


def trial(home, item, stage, action, make=robot, film=None):
    if action is None:
        return {"held": False, "omitted": "no first-film time"}, None
    dynamic = type(action) is str
    original = DEADLINE if dynamic else action
    _, p = make(item["frame"], original, home / "begin")
    sim = build(p, item, stage)
    sink = Watch(sim, item, stage, action, film is not None)
    sim.record = sink
    try:
        result = sim.run(t_max=10.0, fps=200, stop_on_result=False)
    finally:
        sink.close()
    complete = not result["diverged"] and result["t_end"] >= 9.999
    ms = sink.reply if dynamic else original
    _, path = make(item["frame"], ms or DEADLINE, home / "after")
    require(sim.design.motor_program == read(path)["motor_program"], "program differs")
    goal = result.get("reached_goal_s")
    brakes = {e.split(":")[0]: float(t) for t, e in result["events"] if e.endswith(": brake")}
    ts = np.asarray(sink.times)
    ps = np.asarray(sink.position)
    w = measure(ps, ts, goal, item["crest_mm"] / 1000, item["height_mm"] / 1000, brakes) if complete else None
    evidence = None
    if w:
        start = int(np.searchsorted(ts, goal - 1e-6))
        evidence = witness(ts[start : start + 501], ps[start : start + 501])
    bare, red = sink.clients["bare"], sink.clients["red"]
    front = decide(bare.series)
    marked = red_event(red.series, item["span_mm"], item["crest_mm"])
    for client, e in ((bare, front), (red, marked)):
        require(
            (e == client.choice or (client.choice is None and e["reason"] == "incomplete"))
            and e["frame"] + 1 == len(client.series),
            "unreplayable decision",
        )
    require(not dynamic or ms == {"red": marked, "bare": front}[action]["ms"], "controller differed")
    row = {
        "ms": ms,
        "design_sha256": sha(path),
        "complete": bool(complete),
        "end_s": result["t_end"],
        "diverged": bool(result["diverged"]),
        "crossed": bool(result.get("crossed") or result.get("passed")),
        "failure": result.get("failure"),
        "window": w,
        "goal_s": goal,
        "brakes": brakes,
        "bare": front,
        "red": marked,
        "observed_s": sink.observed,
        "midpoint_frame": sink.target,
        "patches": bare.series,
        "marked_x": red.series,
    }
    row["held"] = bool(ms and complete and accepted(row))
    if film is not None:
        record_movie(film, sink.frames)
    return row, evidence


def preview(home):
    data = {}
    for k, s, frame, mirrored in (("low", 220, "J96", False), ("high", 300, "G104", True)):
        g = final_ramp_geometry(s / 10)
        item = {
            "angle": s / 10,
            "frame": frame,
            "span_mm": int(frame[1:]),
            "crest_mm": round(1000 * g["plateau_x_m"], 3),
            "height_mm": round(1000 * g["rise_m"], 3),
            "first": [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.2, 40.0],
            "mirrored": mirrored,
        }
        clip = home / k / "view-SIM.mp4"
        row, _ = trial(home / k, item, "first", INITIAL, old_frame, clip)
        print("PREVIEW RESULT", k, row["bare"], row["red"], row["midpoint_frame"], row["held"], flush=True)
        data[k] = {
            "cal": config(item, "first")["bare"],
            "series": row["patches"],
            "bare": row["bare"],
            "red": row["red"],
            "midpoint_frame": row["midpoint_frame"],
            "held": row["held"],
        }
        emit("dev-" + k, {"film": base64.b64encode(clip.read_bytes()).decode()})
    emit("dev-beam", data)


def packed(raw):
    require(len(raw) == 501 * 13 * 8, "short capture")
    grid = np.frombuffer(raw, dtype=np.uint8).reshape(501, 13, 8)
    return base64.b64encode(zlib.compress(grid.transpose(1, 2, 0).tobytes(), 9)).decode()


def batch_ids(stage):
    return ANGLES if stage == "first" else tuple(a * 10 + j for a in ANGLES for j in (0, 1))


def belongs(stage, job, item):
    s = round(item["angle"] * 10)
    return job == (s if stage == "first" else s * 10 + item["index"] // 3)


def run(stage, job, home):
    require(job in batch_ids(stage), "unsupported batch")
    state = {"lock": freeze(), "programs": checked(home / "designs"), "runs": {}}
    windows = {}
    if stage == "retry":
        require(
            subprocess.check_output(["git", "show", "HEAD:study/motion/beam-first.json"], cwd=ROOT)
            == FIRST.read_bytes(),
            "commit the first decisions before any retry",
        )
        first = read(FIRST)
        require(first["lock"] == freeze() and first["programs"] == state["programs"], "prior actions changed")
        state["first_sha256"] = sha(FIRST)
    for key, item in plan().items():
        if not belongs(stage, job, item):
            continue
        if stage == "retry":
            v = first["runs"][key]
            if v["held"]:
                continue
            actions = options(decide(v["patches"]))
            require(actions == v["actions"], "changed proposal")
        else:
            actions = {"first": INITIAL}
        cache = {}
        result = {}
        for arm, action in actions.items():
            if action not in cache:
                row, evidence = trial(home / key / arm, item, stage, action)
                if evidence is not None:
                    token = hashlib.sha256(evidence).hexdigest()
                    windows[token] = packed(evidence)
                    row["poses"] = token
                cache[action] = row
            result[arm] = cache[action]
        if stage == "first":
            result = result["first"]
            result["actions"] = options(result["bare"])
        state["runs"][key] = result
        print("MEASURE", stage, key, len(windows), flush=True)
    save(home / "batch.json", state)
    save(home / "poses.json", windows)
    emit("beam-" + stage, state)
    emit("pose-" + stage, windows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["preview", "first", "retry"])
    parser.add_argument("--job", type=int)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.stage == "preview":
        preview(args.out or ROOT / "out/beam-preview")
    else:
        run(args.stage, args.job, args.out or ROOT / "out" / ("beam-" + args.stage) / str(args.job))
