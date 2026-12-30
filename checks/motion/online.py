"""Check visual braking while the stock dynamics step. No access to future frames.

The camera and recording sink are attached to this experiment's model instance.
The only runtime edit is to the future brake command of the in-memory design.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from checks.containment import WHEELS, accepted, measure, rig
from checks.motion.brake import full_cases, shuffled, tagged
from checks.motion.records import emit
from forge.io import ROOT, read, require, save, sha
from forge.lab import LABEL, MARK
from forge.repair.chassis import HERE
from forge.repair.event import SLOTS, check_proof
from forge.repair.kit import construct
from forge.tracker import centroids

SENSOR = ROOT / "forge/repair/latch.py"
PROGRAM = ROOT / "checks/motion/rgb_worker.py"
LOOK_X = 0.29
NEAR_HUB_Y = -0.056
DISTANCE = 1.20
FOV = 40.0


def held_out():
    draws = shuffled(16, "camera-feedback/1", [(0.93, 1.13), (0, 0.125), (-0.0015, 0.0015)])
    return {f"rgb{i:02d}": v for i, v in enumerate(draws)}


def calibration():
    scale = 90 / math.tan(math.radians(FOV * 0.5)) / (DISTANCE + NEAR_HUB_Y)
    return {
        "origin_fraction": (159.5 - LOOK_X * scale) / 320,
        "go_s": 0,
        "direction": "right",
        "pixels_per_m": scale,
    }


class Camera:
    """Track an optical dot at the midpoint of the two camera-side hub origins."""

    def __init__(self, sim):
        import mujoco as mj

        self.sim = sim
        self.cam = mj.MjvCamera()
        self.cam.lookat[:] = [LOOK_X, 0, 0.16]
        self.cam.distance = DISTANCE
        self.cam.azimuth = 90
        self.cam.elevation = 0.0
        sim.m.vis.global_.fovy = FOV
        self.renderer = mj.Renderer(sim.m, height=180, width=320)
        self.calibration = calibration()

    def image(self, pose, blocked=False):
        import mujoco as mj

        self.renderer.update_scene(self.sim.d, camera=self.cam)
        scene = self.renderer.scene
        # The stock robot contains red parts. The simulated photography setup
        # uses neutral surface colours and one non-contact marker.
        for i in range(scene.ngeom):
            g = scene.geoms[i]
            g.rgba[0] = min(g.rgba[0], g.rgba[1] + 0.045, g.rgba[2] + 0.045)
        if not blocked:
            mark = np.mean([pose["parts"][k][0] for k in ("wheel_fr", "wheel_rr")], axis=0)
            require(scene.ngeom < scene.maxgeom, "missing marker slot")
            g = scene.geoms[scene.ngeom]
            mj.mjv_initGeom(
                g,
                mj.mjtGeom.mjGEOM_SPHERE,
                np.array([0.014] * 3),
                mark,
                np.eye(3).ravel(),
                np.array([1.0, 0.025, 0.02, 1.0], dtype=np.float32),
            )
            g.emission = 0.68
            scene.ngeom += 1
        rgb = self.renderer.render().copy()
        rgb[:19, :46] = [16, 52, 53]
        for i, g in enumerate("SIM"):
            for j, line in enumerate(LABEL[g]):
                for a, on in enumerate(line):
                    if on == "1":
                        rgb[5 + j * 2 : 7 + j * 2, 8 + 10 * i + a * 2 : 10 + 10 * i + a * 2] = [255] * 3
        return rgb

    def close(self):
        self.renderer.close()


def record_movie(path, frames):
    from forge.vision import decoder

    exe = os.environ.get("RB_ENCODER") or shutil.which("ffmpeg")
    if not exe:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    path.parent.mkdir(parents=True, exist_ok=True)
    args = [
        exe,
        "-v",
        "error",
        "-nostdin",
        "-n",
        "-f",
        "rawvideo",
        "-s",
        "320x180",
        "-r",
        "8",
        "-pix_fmt",
        "rgb24",
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-threads",
        "1",
        "-crf",
        "10",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        "-an",
        "-metadata",
        "comment=" + MARK,
        "-movflags",
        "+faststart",
        str(path),
    ]
    subprocess.run(args, input=b"".join(frame.tobytes() for frame in frames), check=True, timeout=90)
    require(MARK.encode() in path.read_bytes()[:65536], "unlabelled simulation")
    # One contact sheet for inspection. All frames belong to this simulation.
    r = subprocess.run(
        [
            *decoder(),
            str(path),
            "-vf",
            "select='not(mod(n,5))',scale=320:180,tile=2x3",
            "-frames:v",
            "1",
            "-vcodec",
            "mjpeg",
            "-f",
            "image2pipe",
            "-",
        ],
        capture_output=True,
        check=False,
        timeout=100,
    )
    if r.returncode == 0 and r.stdout.startswith(b"\xff\xd8"):
        preview = base64.b64encode(r.stdout).decode()
        for n in range(0, len(preview), 3400):
            print("PREVIEW", "live", n // 3400, preview[n : n + 3400], flush=True)


class Reader:
    def __init__(self, config, *, landmark=False):
        self.tmp = tempfile.TemporaryDirectory()
        files = [SENSOR, PROGRAM]
        module = "rgb_worker"
        if landmark:
            files.extend([ROOT / "forge/repair/landmark.py", PROGRAM.with_name("landmark_rgb.py")])
            module = "landmark_rgb"
        for path in files:
            shutil.copyfile(path, Path(self.tmp.name) / path.name)
        self.p = subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                "-u",
                "-c",
                f"import sys;sys.path.insert(0,'.');from {module} import main;main()",
            ],
            cwd=self.tmp.name,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.p.stdin.write(json.dumps(config).encode() + b"\n")
        self.p.stdin.flush()

    def push(self, frame):
        require(frame.shape == (180, 320, 3) and frame.dtype == np.uint8, "camera shape")
        self.p.stdin.write(frame.tobytes())
        self.p.stdin.flush()
        line = self.p.stdout.readline()
        require(bool(line), "isolated RGB reader exited")
        return json.loads(line)

    def close(self):
        self.p.stdin.close()
        code = self.p.wait(timeout=20)
        reason = self.p.stderr.read().decode()
        self.p.stdout.close()
        self.p.stderr.close()
        self.tmp.cleanup()
        require(code == 0, "stream failure " + reason[-600:])


class Sink:
    """Callback at the simulator's public frame recording boundary."""

    def __init__(self, sim, keep=False, mask=False, fixed=None, *, reader_factory=Reader):
        self.fixed = fixed
        self.sim = sim
        self.camera = Camera(sim)
        self.reader = reader_factory(self.camera.calibration)
        self.trace = []
        self.frames = []
        self.keep = keep
        self.mask = mask
        self.times = []
        self.positions = []
        self.decision = None
        self.moment = None

    def append(self, frame):
        t = frame["t"]
        if t < 0:
            return
        # Record 100 Hz for adjudication independently of the camera clock.
        if t >= len(self.times) * 0.01 - 0.0001:
            self.times.append(t)
            self.positions.append([frame["parts"][n][0] for n in WHEELS])
        if not self.keep and self.decision is not None:
            return
        i = len(self.frames) if self.keep else len(self.trace)
        if t < i * 0.125 - 0.0001 or i >= 80:
            return
        require(abs(t - i * 0.125) < 0.001, "camera clock slipped")
        rgb = self.camera.image(frame, blocked=self.mask and len(self.trace) == 3)
        if self.keep:
            self.frames.append(rgb)
        if self.decision is not None:
            return
        reply = self.reader.push(rgb)
        self.trace.append(reply["x"])
        self.decision = reply["event"]
        if self.decision is None:
            return
        self.moment = t
        ms = self.decision["brake_ms"]
        if ms is None or self.fixed is not None:
            return
        require(
            ms in SLOTS and ms * 0.001 - t >= 0.124 and self.sim._fired == {0}, "cannot schedule future brake"
        )
        self.sim.design.motor_program[-1]["t"] = ms / 1000

    def close(self):
        self.reader.close()
        self.camera.close()


def trial(folder, label, *, keep=False, mask=False, pilot=False, fixed=None):
    scenario = {**full_cases(), **held_out()}[label]
    _, path = construct(tagged(fixed or 4050), folder / "design")
    sim = rig(path, sha(path), scenario)
    sink = Sink(sim, keep, mask, fixed)
    sim.record = sink
    try:
        result = sim.run(t_max=4.15 if pilot else 10.0, stop_on_result=False, fps=200)
    finally:
        sink.close()
    if keep:
        print("MEASURE", label, sink.trace, flush=True)
        record_movie(folder / "visual-SIM.mp4", sink.frames)
        print("MEASURE", "centroids", [None if g is None else g[0] for g in centroids(sink.frames)])
    brakes = {
        e.split(":")[0]: float(t) for t, e in result["events"] if e in ("motor_f: brake", "motor_r: brake")
    }
    chosen = fixed or (sink.decision or {}).get("brake_ms")
    entry = {
        "x": sink.trace,
        "fixed_ms": fixed,
        "event": sink.decision,
        "at_s": sink.moment,
        "brakes": brakes,
        "held": False,
        "crossed": bool(result.get("crossed") or result.get("passed")),
        "goal_s": result.get("reached_goal_s"),
        "diverged": bool(result["diverged"]),
        "window": None,
    }
    if chosen is not None:
        _, design = construct(tagged(chosen), folder / "actual")
        proof = read(HERE / "brake-picks.json")["qualifications"][str(chosen)]
        check_proof(str(chosen), design, proof)
        require(sim.design.motor_program == read(design)["motor_program"], "compiled branch differs")
        entry["design_sha256"] = sha(design)
        if not pilot and not entry["diverged"] and result["t_end"] >= 9.999:
            entry["window"] = measure(
                np.array(sink.positions),
                np.array(sink.times),
                entry["goal_s"],
                sim.ob.params["plateau_x_m"],
                sim.ob.params["rise_m"],
                brakes,
            )
            entry["held"] = accepted(entry)
    return entry


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("mode", choices=("pilot", "grade"))
    cmd.add_argument("--out", type=Path, default=ROOT / "out/stream")
    opt = cmd.parse_args()
    ex = opt.out
    if opt.mode == "pilot":
        value = trial(ex, "nominal", keep=True, pilot=True)
        print("MEASURE", "pilot", value["event"], value["brakes"])
        require(value["event"] and value["event"]["reason"] == "crossing", "calibration failed")
    else:
        data = {"camera": calibration(), "trigger": sha(SENSOR), "reader": sha(PROGRAM), "trials": {}}
        for name in full_cases():
            value = trial(ex / name, name, keep=name == "nominal")
            data["trials"][name] = value
            print("MEASURE", name, value["event"], value["held"], flush=True)
        test = trial(ex / "mask", "nominal", mask=True, pilot=True)
        require(
            test["event"] == {"frame": 3, "brake_ms": None, "reason": "invalid marker"}, "bad marker accepted"
        )
        data["mask"] = test
        data["fixed_preview"] = trial(ex / "timer", "nominal", fixed=3850, keep=True)
        data["novel"] = {}
        for label in held_out():
            row = {
                "event": trial(ex / label / "event", label),
                "timer": trial(ex / label / "timer", label, fixed=3050),
            }
            data["novel"][label] = row
            print(
                "MEASURE",
                label,
                row["event"]["event"],
                row["event"]["held"],
                row["timer"]["held"],
                flush=True,
            )
        data["clips"] = {k: sha(ex / k / "visual-SIM.mp4") for k in ("nominal", "timer")}
        save(ex / "online.json", data)
        emit("online", data)
        for key in data["clips"]:
            emit(
                "clip-" + key,
                {"video": base64.b64encode((ex / key / "visual-SIM.mp4").read_bytes()).decode()},
            )
