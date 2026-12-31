"""A varied 24 Hz image formation model for the prospective camera test.
No pose enters a decision. All observations pass through an MP4 decoder.
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
from random import Random

import numpy as np

from forge.io import require
from forge.lab import LABEL, MARK
from forge.repair.video import sample
from forge.tracker import red_track


def setup(key, index):
    rng = Random("sim-camera/1/" + key)
    scale = round(rng.uniform(147, 255), 3)
    direction = rng.choice(["left", "right"])
    origin = rng.randint(50, 67)
    if direction == "left":
        origin = 319 - origin
    go = rng.randrange(1, 8)
    cam = {"go_s": go / 8, "pixels_per_m": scale, "direction": direction, "origin_fraction": origin / 320}
    estimate = {
        **cam,
        "pixels_per_m": 2 * round(scale / 2),
        "origin_fraction": (origin + rng.choice([-1, 1])) / 320,
    }
    return {
        "camera": cam,
        "estimate": estimate,
        "crf": rng.randrange(15, 30),
        "light": round(rng.uniform(0.79, 1.025), 4),
        "radius": rng.randrange(7, 14),
        "seed": rng.randrange(2**31),
        "obstruct": index % 12 == 0,
    }


def frames(draw, model, poses, settings, *, display=False):
    c = settings["camera"]
    start = round(c["go_s"] * 8)
    sign = 1 if c["direction"] == "right" else -1
    scale = c["pixels_per_m"] * 0.002
    origin = 0.5 + c["origin_fraction"] * 640
    ground = 266
    rows, cols = 360, 640
    rng = np.random.default_rng(settings["seed"])
    # Texture and shading stay stationary for each view. The camera is orthographic.
    yy, xx = np.mgrid[:rows, :cols]
    base = rng.uniform([181, 193, 191], [220, 231, 221])
    background = base + (yy[:, :, None] / rows - 0.5) * 30 + rng.normal(0, 3, (rows, cols, 1))
    plate = background.copy()
    scene_x = (np.arange(cols) - origin) / (sign * scale)
    heights = np.full(cols, -500.0)
    for (x, z), (b, w) in draw.paths():
        mask = (scene_x >= x) & (scene_x <= b)
        heights[mask] = z + (scene_x[mask] - x) * (w - z) / (b - x)
    for x, r in draw.ridges:
        delta = abs(scene_x - x)
        mask = delta <= r
        heights[mask] = np.maximum(heights[mask], np.sqrt(r**2 - delta[mask] ** 2))
    y = ground - heights * scale
    plate[(yy >= y) & (yy <= y + 14)] = [67, 82, 85]
    plate[abs(yy - y) < 1.6] = [248, 241, 225]
    plate[yy > 333] *= 0.9
    # The first and last long ticks are at X=0 and X=200 mm in the marker plane.
    points = np.rint(origin + sign * scale * np.arange(0, 201, 10)).astype(int)
    plate[51:54, min(points) : max(points) + 1] = [33, 55, 60]
    for i, x in enumerate(points):
        plate[39 if i % 10 == 0 else 45 : 54, x - 1 : x + 2] = [33, 55, 60]
    plate[0:29] = [23, 56, 59]
    for i, g in enumerate("SIM"):
        for j, line in enumerate(LABEL[g]):
            for a, on in enumerate(line):
                if on == "1" or not display:
                    plate[6 + j * 3 : 9 + j * 3, 12 + 14 * i + a * 3 : 15 + 14 * i + a * 3] = [250, 252, 221]
    factor = settings["light"]
    plate = np.clip(plate * factor, 0, 255).astype(np.uint8)
    # Generate one perspective-independent luminance dither tile and translate it over time.
    noise = rng.integers(-3, 4, size=(220, 240, 1), dtype=np.int16)
    radius = model["radius"] * 1000
    back = -model["front_weight"] * model["base"] * 1000
    front = back + model["base"] * 1000
    zoff = 1000 * model["height"] - radius
    t = np.asarray(poses, dtype=float)
    for frame in range(3 * (len(poses) + start)):
        moment = max(0.0, min(len(poses) - 1.0, (frame - 1) / 3 - start))
        i = math.floor(moment)
        x, z, rot, _spin = t[i] * (1 - moment + i) + t[min(i + 1, len(poses) - 1)] * (moment - i)
        u = origin + sign * x * 5 * scale
        v = ground - z * 5 * scale
        l, r = max(0, int(u) - 82), min(cols, int(u) + 82)
        a, b = max(0, int(v) - 84), min(rows, int(v) + 84)
        img = plate.copy()
        if r > l and b > a:
            patch = img[a:b, l:r].astype(np.int16)
            dx = (xx[a:b, l:r] - u) * sign / scale
            dz = (v - yy[a:b, l:r]) / scale
            cs, sn = math.cos(rot / 1000), math.sin(rot / 1000)
            fwd = dx * cs + dz * sn
            up = dz * cs - dx * sn
            patch[(back - 8 <= fwd) & (fwd <= front + 8) & (-zoff - 4 <= up) & (up < 9)] = [7, 91, 89]
            patch[(abs(fwd) <= 20) & (up >= 9) & (up < 45)] = [42, 60, 69]
            for axle in (back, front):
                dist = (fwd - axle) ** 2 + (up + zoff) ** 2
                patch[dist <= radius**2] = [23, 34, 37]
                patch[dist < (0.62 * radius) ** 2] = [166, 180, 181]
                patch[dist < (0.20 * radius) ** 2] = [46, 58, 54]
            if not (settings["obstruct"] and 4 <= moment < 5):
                patch[dx**2 + dz**2 <= (settings["radius"] / scale) ** 2] = np.array([244, 19, 25]) * factor
            k = frame % 47
            patch += noise[k : k + b - a, k : k + r - l]
            img[a:b, l:r] = np.clip(patch, 0, 255)
        yield img


def film(path, draw, model, poses, settings, *, display=False):
    exe = os.environ.get("RB_ENCODER") or shutil.which("ffmpeg")
    if not exe:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    require(not path.exists(), "use a fresh film name")
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = [
        exe,
        "-v",
        "error",
        "-nostdin",
        "-n",
        "-f",
        "rawvideo",
        "-s",
        "640x360",
        "-r",
        "24",
        "-pix_fmt",
        "rgb24",
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-threads",
        "1",
        "-preset",
        "veryfast",
        "-crf",
        str(settings["crf"]),
        "-pix_fmt",
        "yuv420p",
        "-an",
        "-metadata",
        "comment=" + MARK,
        "-movflags",
        "+faststart",
        str(path),
    ]
    with subprocess.Popen(flags, stdin=subprocess.PIPE) as writer:
        for rgb in frames(draw, model, poses, settings, display=display):
            writer.stdin.write(rgb.tobytes())
        writer.stdin.close()
        require(writer.wait(timeout=90) == 0, "MP4 encoder failed")
    require(MARK.encode() in path.read_bytes()[:65536], "missing simulation label")
    dots = red_track(path)
    return tuple(sample(dots, settings[k]) for k in ("camera", "estimate"))
