"""Bounded offline MP4 sampling. Outputs screen-space signals, never a physical verdict."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import numpy as np

from .io import require

HZ, WIDTH, HEIGHT = 8, 160, 90


def decoder():
    exe = os.environ.get("RB_FFMPEG") or shutil.which("ffmpeg")
    if not exe:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    return [exe, "-v", "error", "-nostdin", "-protocol_whitelist", "file", "-i"]


def frames(path):
    path = Path(path).resolve(strict=True)
    require(path.is_file() and path.suffix.lower() == ".mp4", "expected a local MP4")
    program = decoder()
    cmd = [*program, str(path)]
    cmd += ["-vf", "fps=8,scale=160:90:flags=area,format=gray",
                "-frames:v", "961", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    data = subprocess.run(cmd, capture_output=True, timeout=90)
    require(data.returncode == 0, data.stderr.decode(errors="replace")[:400] or "video decoding failed")
    n, tail = divmod(len(data.stdout), WIDTH*HEIGHT)
    require(not tail and 3 <= n <= 960, "clip must have 3 to 960 samples at 8 fps")
    return np.frombuffer(data.stdout, dtype=np.uint8).reshape((-1, HEIGHT, WIDTH))


def signals(images):
    """A motion envelope and a visible horizontal extent, with explicit quality flags.

    Ignore the border. Remove global exposure changes before differencing. A static
    camera, no cut, and a moving robot dominant in the ROI are prerequisites for
    interpreting these numbers as a proxy for travel.
    """
    a = images[:, 6:-6, 4:-4].astype(np.float32)
    delta = np.diff(a, axis=0)
    delta -= np.median(delta, axis=(1, 2), keepdims=True)
    foreground = np.abs(delta) > 22
    fractions = foreground.mean(axis=(1, 2))
    activity = fractions >= 0.002
    mass = foreground.sum(axis=1)
    x = (mass @ np.linspace(0, 1, mass.shape[1])) / np.maximum(mass.sum(axis=1), 1)
    valid = x[activity & (fractions < .38)]
    flags = []
    if any(fractions > .38):
        flags.append("camera movement or cut")
    if len(valid) < 4:
        flags.append("sparse motion")
    span = float(np.ptp(np.quantile(valid, [.1, .9]))) if len(valid) >= 4 else None
    return {"frames": len(images), "sample_hz": HZ, "duration_proxy_s": len(images)/HZ,
            "active_fraction": round(float(activity.mean()), 4),
            "motion_span": round(span, 4) if span is not None else None,
            "flags": flags, "motion_curve": [round(float(a), 4) for a in fractions]}


def compare(sim, real):
    """Contrast observations without treating different cameras as a common ruler."""
    a, b = signals(sim), signals(real)
    span = [o["motion_span"] for o in (a, b)]
    return {"sim": a, "real": b, "active_fraction_delta": round(b["active_fraction"]-a["active_fraction"], 4),
            "span_delta": None if None in span else round(span[1]-span[0], 4),
            "scope": "Screen-space cues only. No metric registration between cameras."}
