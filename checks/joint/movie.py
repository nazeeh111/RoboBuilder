"""Render and measure the disclosed Box2D stall. No outcome labels in the tracker.

From the project root with BOX2D set as in checks.joint.box, Pillow, NumPy
and FFmpeg with libx264 installed, run python -m checks.joint.movie.
Set RB_ENCODER for a nonstandard FFmpeg path. Only regeneration uses Pillow.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
from functools import cache
from math import cos, pi, sin, sqrt
from pathlib import Path

import numpy as np

from checks.joint.cell import task, world
from checks.joint.world import watch
from forge.io import ROOT, read, require, save, sha
from forge.joint.camera import HZ, recover
from forge.joint.design import initial
from forge.joint.task import RAD

W, H = 960, 720
X, Y = 326, 190
PX_M = 2400
FONTS = ROOT / "forge/viewer/fonts"


@cache
def font(size):
    from PIL import ImageFont

    return ImageFont.truetype(str(FONTS / "PlexMono.ttf"), size)


def steel(color):
    return tuple(color + c for c in (0, 5, 10))


@cache
def disc(radius, material="steel"):
    """Light a bevelled, turned metal face with fixed lamps in camera space."""
    from PIL import Image

    y, x = np.mgrid[-radius:radius, -radius:radius].astype(np.float32) + 0.5
    d = np.hypot(x, y)
    a = np.arctan2(y, x)
    grain = 3 * np.cos(4.7 * d)
    gloss = 23 * np.cos(2 * a + 1.2) + 18 * np.sin(4 * a) + grain
    edge = radius - d
    rim = np.clip(1 - edge / max(1.6, radius * 0.074), 0, 1)
    level = 157 + gloss - 72 * rim * (1 + np.sin(a + 0.7))
    if material == "dark":
        level = 50 + gloss * 0.4 - 22 * rim * (1 + np.sin(a + 0.7))
    rgb = level[..., None] + np.array([0.0, 5.0, 10.0])
    if material == "brass":
        rgb = (level + 42)[..., None] * np.array([1.17, 0.733, 0.255])
    return Image.fromarray(
        np.clip(np.dstack((rgb, 255 * np.clip(edge + 0.5, 0, 1))), 0, 255).astype(np.uint8)
    )


def mount(frame, center, radius, material="steel"):
    d = disc(radius, material)
    frame.paste(d, (round(center[0]) - radius, round(center[1]) - radius), d)


def bolt(frame, center, radius, angle=0.0):
    from PIL import ImageDraw

    draw = ImageDraw.Draw(frame)
    mount(frame, center, radius + 2, "dark")
    mount(frame, center, radius)
    x, y = center
    draw.polygon(
        [
            (x + 0.52 * radius * cos(angle + i * pi / 3), y + 0.52 * radius * sin(angle + i * pi / 3))
            for i in range(6)
        ],
        fill="#11161b",
    )


def fixture(rig):
    from PIL import Image, ImageDraw

    rng = np.random.default_rng(813)
    i, j = np.ogrid[:H, :W]
    falloff = np.hypot(0.75 * j - 260, i - 120) / H
    light = 43 - 22 * falloff + rng.normal(0, 1.5, (H, W))
    frame = Image.fromarray((light[..., None] + [0, 6, 11]).astype(np.uint8))
    draw = ImageDraw.Draw(frame)
    for x in (61, 556, 878):
        for width, value in ((56, 8), (49, 112), (45, 47), (17, 81), (13, 13), (4, 23)):
            draw.line((x, 0, x, H), fill=steel(value), width=width)
        for y in (93, 665):
            bolt(frame, (x, y), 10)
    hw, hh = (round(s * PX_M / 2000) for s in (rig.width, rig.height))
    lower = Y + hh
    draw.rounded_rectangle((X - hw - 2, Y - hh, X + hw + 3, lower + 8), radius=12, fill="#111820")
    draw.rounded_rectangle((X - hw - 1, Y - hh, X + hw + 1, lower + 1), radius=12, fill="#8c99a3")
    # Fixed front plate with a slight satin finish.
    mask = Image.new("L", frame.size)
    ImageDraw.Draw(mask).rounded_rectangle((X - hw, Y - hh, X + hw, lower), radius=12, fill=255)
    light = 76 - 27 * falloff + rng.normal(0, 1.6, (H, W)) + rng.normal(0, 0.65, (H, 1))
    frame.paste(Image.fromarray((light[..., None] + [0, 6, 11]).astype(np.uint8)), mask=mask)
    for col in range(-5, 6):
        for row in range(-4, 6):
            x, y = X + 48 * col, Y + 48 * row
            draw.line((x - 4, y, x + 4, y), fill="#5d6369")
            draw.line((x, y - 4, x, y + 4), fill="#5d6369")
    for x in (X - hw + 24, X + hw - 24):
        bolt(frame, (x, lower - 24), 10)
    # Motor housing, fixed flange and retaining screws.
    draw.rounded_rectangle((X - 78, Y - 76, X + 80, Y + 85), radius=18, fill="#171a1e")
    draw.rounded_rectangle(
        (X - 78, Y - 80, X + 78, Y + 79), radius=18, fill="#242b32", outline="#8d98a0", width=2
    )
    for dx in (-59, 59):
        for dy in (-60, 60):
            bolt(frame, (X + dx, Y + dy), 8)
    for radius, material in ((70, "dark"), (66, "steel"), (63, "dark"), (53, "steel"), (51, "dark")):
        mount(frame, (X, Y), radius, material)
    pale = "#eef4f4"
    draw.rounded_rectangle((30, 24, 254, 60), radius=5, fill="#b6f7e2")
    draw.text((142, 42), "SIMULATION / BOX2D", font=font(18), anchor="mm", fill="#10262a")
    draw.text((824, 42), "RB  /  LIFT  01", font=font(17), anchor="rm", fill=pale)
    # Scale is static, outside the swept load, with no target or angle readout.
    for j in range(96):
        v = j * RAD
        r = 476
        length = 19 if j % 15 == 0 else 11 if j % 5 == 0 else 6
        color = "#c0c9ce" if j % 5 == 0 else "#8998a1"
        draw.line(
            (X + r * sin(v), Y + r * cos(v), X + (r + length) * sin(v), Y + (r + length) * cos(v)),
            fill=color,
            width=2 if j % 5 == 0 else 1,
        )
    draw.line((89, 618, 209, 618), fill=pale, width=2)
    for x in (89, 209):
        draw.line((x, 613, x, 623), fill=pale, width=2)
    draw.text((149, 641), "50 mm", font=font(16), anchor="mm", fill=pale)
    return frame


def render(background, rig, angle, rng):
    from PIL import Image, ImageDraw, ImageFilter

    frame = background.copy()
    reach = rig.link.reach * PX_M
    # For the given payload inertia a solid cylinder has I = m r² / 2.
    radius = round(PX_M * sqrt(2 * rig.link.inertia / rig.link.mass))
    sn, cs = sin(angle), cos(angle)

    def place(length, w=0):
        return X + length * sn + w * cs, Y + length * cs - w * sn

    end = place(reach)
    shade = Image.new("L", (W, H))
    sd = ImageDraw.Draw(shade)
    cx, cy = end[0] + 7, end[1] + 11
    sd.line((X + 7, Y + 11, cx, cy), fill=154, width=50)
    sd.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=164)
    frame.paste((3, 6, 9), mask=shade.filter(ImageFilter.GaussianBlur(8)))
    # Reproject every vertex, including the central lightening channel.
    draw = ImageDraw.Draw(frame)
    for a, b, width, color in (
        (0, rig.link.bar * PX_M, 27, "#111820"),
        (0, rig.link.bar * PX_M, 25, "#c7d2d7"),
        (0, rig.link.bar * PX_M, 22, "#6f8392"),
        (60, 308, 15, "#364651"),
        (64, 304, 12, "#222c34"),
    ):
        draw.polygon([place(a, width), place(b, width), place(b, -width), place(a, -width)], fill=color)
    for offset in (81, 151, 221, 291):
        bolt(frame, place(offset), 7, -angle)
    for center, r, style in (
        ((X, Y), 46, "steel"),
        ((X, Y), 41, "dark"),
        (end, radius + 2, "dark"),
        (end, radius, "brass"),
        (end, radius - 8, "dark"),
        (end, radius - 11, "brass"),
        (end, 22, "steel"),
    ):
        mount(frame, center, r, style)
    for n in range(4):
        phi = n * pi / 2 - angle + 0.3
        bolt(frame, (X + 30 * cos(phi), Y + 30 * sin(phi)), 6, phi)
    bolt(frame, (X, Y), 17, -angle)
    bolt(frame, end, 16, -angle)
    for sign in (-1, 1):
        bolt(frame, place(reach, sign * 34), 6, -angle)
    # Low-level sensor grain. No motion, tags or fiducials are added in post.
    grain = rng.integers(-2, 3, (H, W, 1), dtype=np.int16)
    return np.clip(np.asarray(frame) + grain, 0, 255).astype(np.uint8)


def simulation():
    rig, _ = task("lift")
    grade, trace = watch(rig, initial(rig), world(0.0), "box")
    require(not grade["passed"] and not grade["touched"], "expected an unassisted stall")
    return rig, trace[:, 0]


def make(folder):
    encoder = os.getenv("RB_ENCODER") or shutil.which("ffmpeg")
    require(encoder, "set RB_ENCODER to an FFmpeg executable with libx264")
    rig, q = simulation()
    folder.mkdir(parents=True, exist_ok=False)
    save(
        folder / "camera.json",
        {
            "pivot": [X / W, Y / H],
            "point": [X / W, (Y + rig.link.reach * PX_M) / H],
            "direction": 1,
            "angle_deg": 0,
            "go_s": 0,
            "patch_fraction": 0.030,
        },
    )
    cmd = [
        encoder,
        "-loglevel",
        "error",
        "-n",
        "-f",
        "rawvideo",
        "-s",
        f"{W}x{H}",
        "-r",
        str(HZ),
        "-pix_fmt",
        "rgb24",
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-threads",
        "1",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(folder / "lift.mp4"),
    ]
    background = fixture(rig)
    rng = np.random.default_rng(417)
    # The motion ends between video frames. Hold just the final angle for
    # the last partial interval so the tracker can bracket the final tick.
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i in range(int(np.ceil(HZ * rig.duration)) + 1):
            frame = render(background, rig, q[min(round(i * 1000 / HZ), len(q) - 1)], rng)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        require(proc.wait(timeout=60) == 0, "cannot encode MP4")


def check(folder):
    rig, q = simulation()
    video = folder / "lift.mp4"
    position, report = recover(video, read(folder / "camera.json"), rig)
    err = np.abs(position - q[::10]) / RAD
    require(np.isfinite(err).all() and np.mean(err) < 0.35 and np.max(err) < 1.2, "camera check failed")
    print(
        f"{report['visible']}/{report['total']} visible, {len(err)} joint ticks, "
        f"mean {err.mean():.4f}°, max {err.max():.4f}°, final {position[-1] / RAD:.4f}° vs {q[-1] / RAD:.4f}°"
    )
    print(video, video.stat().st_size, sha(video))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--out", type=Path, default=ROOT / "out/LiftCamera", help="new folder")
    options.add_argument("--check", type=Path, help="verify an existing folder instead of rendering")
    args = parser.parse_args()
    if args.check is None:
        make(args.out)
    check(args.check or args.out)
