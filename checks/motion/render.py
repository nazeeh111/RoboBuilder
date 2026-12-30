"""An orthographic instrument view of sampled free-body poses. No outcomes are drawn."""

from __future__ import annotations

import math
import os
import shutil
import subprocess

import numpy as np

from forge.io import require
from forge.lab import MARK
from forge.repair.video import CALIBRATION, decode


def frames(drawing, robot, poses, *, display=False):
    """Draw at 200 px/m with a 5 px fiducial at the simulated frame origin."""
    grid = np.full((180, 320, 3), [244, 246, 242], dtype=np.uint8)
    grid[0:18] = (21, 48, 57)
    grid[18::10, ::10] = (198, 209, 204)
    floor = 142
    for x in (60, 100):
        grid[18:, x] = (136, 169, 168)
    # SIM, rendered with fixed glyphs. No name, elapsed state or program code.
    from forge.lab import LABEL

    for i, g in enumerate("SIM"):
        for j, row in enumerate(LABEL[g]):
            for c, on in enumerate(row):
                if on == "1" or not display:
                    grid[4 + j * 2 : 6 + j * 2, 9 + 9 * i + 2 * c : 11 + 9 * i + 2 * c] = 255
    for (x, z), (x1, z1) in drawing.paths():
        u = np.linspace(0, 1, 400)
        a = np.rint(60 + (x + (x1 - x) * u) / 5).astype(int)
        b = np.rint(floor - (z + (z1 - z) * u) / 5).astype(int)
        if display:
            # Original study films wrapped negative approach coordinates around the right edge.
            # Remove the extra background strip for presentation. The marker never touches it.
            visible = (a >= 0) & (a < grid.shape[1])
            a, b = a[visible], b[visible]
        for d in range(4):
            grid[b + d, a] = (45, 71, 77)
    yy, xx = np.mgrid[:180, :320]
    for x, r in drawing.ridges:
        grid[(xx - (60 + x / 5)) ** 2 + (yy - floor) ** 2 <= (r / 5) ** 2] = (56, 80, 88)
    rad = robot["radius"] * 200
    base = robot["base"] * 200
    a = -robot["front_weight"] * base
    h = (robot["height"] - robot["radius"]) * 200
    for index, (x, z, angle, spin) in enumerate(poses):
        image = grid.copy()
        # CoM x and z already quantized to the 5 mm display grid.
        u, v = 60 + x, floor - z
        cs, sn = math.cos(angle / 1000), math.sin(angle / 1000)
        dx = (xx - u) * cs - (yy - v) * sn
        dz = (xx - u) * sn + (yy - v) * cs
        image[(dx >= a - 3) & (dx <= a + base + 3) & (dz >= -6) & (dz <= h)] = (11, 114, 126)
        image[(abs(dx) <= 6) & (dz >= -11) & (dz < -6)] = (47, 61, 70)
        for xwheel in (a, a + base):
            d = (dx - xwheel) ** 2 + (dz - h) ** 2
            image[d <= rad**2] = (22, 42, 48)
            image[d <= (rad * 0.65) ** 2] = (206, 212, 208)
            image[
                (d <= (rad * 0.63) ** 2)
                & (abs((dx - xwheel) * math.sin(spin / 1000) - (dz - h) * math.cos(spin / 1000)) < 0.8)
            ] = (54, 89, 100)
        image[(xx - u) ** 2 + (yy - v) ** 2 <= 25] = (250, 13, 12)
        image[8:10, 60 : 60 + 4 * index] = (115, 219, 194)
        yield image


def capture(path, drawing, robot, poses, quality=12, *, display=False):
    """Round trip through the video codec and decoder. Never substitute simulator positions."""
    executable = os.environ.get("RB_ENCODER") or shutil.which("ffmpeg")
    if not executable:
        import imageio_ffmpeg

        executable = imageio_ffmpeg.get_ffmpeg_exe()
    require(not path.exists() and len(poses) <= 49, "unexpected output or sequence length")
    path.parent.mkdir(parents=True, exist_ok=True)
    args = [
        executable,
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
        "-preset",
        "veryfast",
        "-crf",
        str(quality),
        "-pix_fmt",
        "yuv420p",
        "-an",
        "-metadata",
        "comment=" + MARK,
        "-movflags",
        "+faststart",
        str(path),
    ]
    batch = b"".join(im.tobytes() for im in frames(drawing, robot, poses, display=display))
    subprocess.run(args, input=batch, check=True, timeout=90)
    require(MARK.encode() in path.read_bytes()[:65536], "unmarked simulated fixture")
    return decode(path, CALIBRATION)
