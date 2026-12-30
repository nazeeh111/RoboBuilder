"""A two-click diagnostic. Only numerical results are retained from public, physical footage."""

from __future__ import annotations

import argparse
import base64
import math
import subprocess
from pathlib import Path

import numpy as np

from checks.motion.brake import shuffled
from checks.motion.landmark_test import build
from checks.motion.online import DISTANCE, FOV, LOOK_X, Camera
from checks.motion.records import emit
from checks.motion.unmarked import DEV, frames, gallery, trace
from forge.io import ROOT, digest, read, require, save, sha
from forge.lab import MARK
from forge.repair.chassis import HERE
from forge.repair.kit import construct, lookup
from robobuilder.core.obstacles import final_ramp_geometry

JS = ROOT / "forge/viewer/repair/hubs.js"
ANNOTATIONS = HERE / "hub-annotations.json"
CLIP = "25/0/F104-3"
FRONT = ("wheel_rr", "wheel_fr")


def project(frame, flip):
    points = []
    for k in FRONT:
        x, y, z = frame["parts"][k][0]
        scale = 135 / math.tan(math.radians(FOV / 2)) / (DISTANCE + y)
        u = 239.5 + (x - LOOK_X) * scale
        points.append([round(479 - u if flip else u, 3), round(134.5 - (z - 0.16) * scale, 3)])
    return points


class Store:
    def __init__(self, sim, flip):
        import mujoco as mj

        self.images = []
        self.truth = []
        self.done = False
        self.flip = flip
        self.camera = Camera(sim)
        self.camera.close()
        self.camera.renderer = mj.Renderer(sim.m, height=270, width=480)

    def append(self, frame):
        if self.done or len(self.images) > 48 or frame["t"] < len(self.images) / 12 - 0.0001:
            return
        require(abs(frame["t"] - len(self.images) / 12) < 0.011, "camera timing")
        points = project(frame, self.flip)
        if any(not (12 <= x <= 467 and 12 <= y <= 257) for x, y in points):
            self.done = True
            return
        rgb = self.camera.image(frame, blocked=True)
        self.images.append(rgb[:, ::-1].copy() if self.flip else rgb)
        self.truth.append(points)


def movie(path, images):
    import imageio_ffmpeg

    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-nostdin",
            "-v",
            "error",
            "-n",
            "-f",
            "rawvideo",
            "-s",
            "480x270",
            "-r",
            "12",
            "-pix_fmt",
            "rgb24",
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-crf",
            "14",
            "-threads",
            "1",
            "-pix_fmt",
            "yuv420p",
            "-an",
            "-metadata",
            "comment=" + MARK,
            "-movflags",
            "+faststart",
            str(path),
        ],
        input=b"".join(x.tobytes() for x in images),
        check=True,
        timeout=90,
    )
    require(MARK.encode() in path.read_bytes()[:65536], "missing simulation label")


def estimate(images, points):
    try:
        return trace(images, points)
    except ValueError as exc:
        if "Pick contrast-rich" in str(exc) or "Place the points" in str(exc):
            return [{"points": None, "reason": "insufficient patch for two first-frame annotations"}]
        raise


def render(folder):
    table = {}
    for angle in (25, 29):
        geometry = final_ramp_geometry(angle)
        draws = shuffled(3, f"unmarked-v1/{angle}", [(0.94, 1.11), (0, 0.095), (-0.001, 0.001)])
        for i, values in enumerate(draws):
            for key in ("F104-3", "K88-large-4"):
                case = f"{angle}/{i}/{key}"
                _, p = construct(key, folder / case)
                lookup(key, p)
                item = {"angle": angle, "crest_mm": round(1000 * geometry["plateau_x_m"], 3), "first": values}
                sim = build(p, item, "first")
                store = Store(sim, i % 2)
                sim.record = store
                try:
                    r = sim.run(t_max=4.025, stop_on_result=False, fps=120)
                finally:
                    store.camera.close()
                require(store.images and len(store.images) == len(store.truth), "empty view")
                x = np.asarray(store.images, dtype=np.int32)
                gray = ((77 * x[:, :, :, 0] + 150 * x[:, :, :, 1] + 29 * x[:, :, :, 2] + 128) >> 8).astype(
                    np.uint8
                )
                pair = store.truth[0]
                observed = estimate(gray, pair)
                table[case] = {
                    "design_sha256": sha(p),
                    "initial_only": pair,
                    "reference": store.truth,
                    "readings": observed,
                    "left_view": bool(i % 2),
                    "diverged": bool(r["diverged"]),
                    "border": store.done,
                }
                print("MEASURE", case, len(gray), len(observed), flush=True)
                if case == CLIP:
                    movie(folder / "unmarked-SIM.mp4", store.images)
    result = {
        "tracker": sha(JS),
        "cases": table,
        "clip_sha256": sha(folder / "unmarked-SIM.mp4"),
        "clip": CLIP,
        "scope": "12 Hz full-model renders. Comparison points are projected part origins. No physical trials.",
    }
    save(folder / "hub-sim.json", result)
    emit("hub-sim", result)
    emit("unmarked-film", {"video": base64.b64encode((folder / "unmarked-SIM.mp4").read_bytes()).decode()})
    print("RESULT", score_sim(result))


def error(measured, actual):
    def angle(pair):
        return math.atan2(pair[0][1] - pair[1][1], pair[1][0] - pair[0][0])

    delta = angle(measured) - angle(actual)
    return {
        "pixels": [round(math.dist(x, y), 3) for x, y in zip(measured, actual, strict=True)],
        "degrees": round(abs(math.degrees(math.atan2(math.sin(delta), math.cos(delta)))), 3),
    }


def metrics(errors):
    pixel = [v for r in errors for v in r["pixels"]]
    degrees = [r["degrees"] for r in errors]

    def summary(xs):
        return {
            k: round(float(np.quantile(xs, v)), 3) if xs else None
            for k, v in (("median", 0.5), ("p95", 0.95), ("max", 1.0))
        }

    return {
        "measured_pairs": len(errors),
        "endpoint_px": summary(pixel),
        "angle_deg": summary(degrees),
        "errors_over_5px": sum(x > 5 for x in pixel),
        "pairs_over_5px": sum(max(d["pixels"]) > 5 for d in errors),
    }


def score_sim(data):
    require(data["tracker"] == sha(JS) and len(data["cases"]) == 12, "different measurement experiment")
    errors = []
    done = possible = 0
    for example in data["cases"].values():
        measured = example["readings"]
        true = example["reference"]
        require(
            not example["diverged"]
            and (len(true) == 49 or example["border"])
            and measured
            and len(measured) <= len(true),
            "incomplete reference series",
        )
        require(true[0] == example["initial_only"], "wrong start")
        possible += len(true) - 1
        done += int(len(measured) == len(true) and measured[-1]["points"] is not None)
        for i, r in enumerate(measured[1:], 1):
            if r["points"]:
                errors.append(error(r["points"], true[i]))
    return {"episodes": 12, "complete": done, "available_pairs": possible, **metrics(errors)}


def real(root):
    manual = read(ANNOTATIONS)

    def observe(key, seed):
        path = gallery(root, key)
        buf = frames(path)
        seq = estimate(buf, seed)
        return {"sha256": sha(path), "start": seed, "frames": len(buf), "readings": seq}

    rows = {}
    errors = []
    for key, marks in manual["files"].items():
        entry = observe(key, marks[0])
        seq = entry["readings"]
        checks = []
        for i, truth in zip(manual["frames"][1:], marks[1:], strict=True):
            actual = seq[i]["points"] if i < len(seq) else None
            err = error(actual, truth) if actual and truth else None
            if err:
                errors.append(err)
            checks.append({"i": i, "visible": bool(truth), "measured": bool(actual), "difference": err})
        rows[key] = {**entry, "checks": checks}
    result = {
        "tracker": sha(JS),
        "annotation_sha256": sha(ANNOTATIONS),
        "held_out": rows,
        "summary": metrics(errors),
        "examples": {k: observe(k, x) for k, x in DEV.items()},
        "scope": "Gallery only. Human readings, no calibrated truth, outcome, contact or action credit.",
    }
    print("OBSERVED", result["summary"])
    return result


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--out", type=Path, default=ROOT / "out/unmarked")
    cmd.add_argument("--gallery", type=Path)
    args = cmd.parse_args()
    if args.gallery:
        record = real(args.gallery)
        save(args.out / "hub-gallery.json", record)
        print("DIGEST", digest(record))
    else:
        render(args.out)
