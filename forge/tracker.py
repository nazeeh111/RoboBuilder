"""Optional measurement of a fixed-camera side view. No outcome is inferred."""

from __future__ import annotations

from pathlib import Path
import subprocess

import numpy as np

from .io import require
from .vision import decoder

FPS = 8
SIZE = (320, 180)


def red_track(clip):
    """Decode luma-independent colour and find an isolated red fiducial on a calibrated side view."""
    path = Path(clip).resolve(strict=True)
    require(path.suffix.lower() == ".mp4", "use a local MP4")
    cmd = [
        *decoder(),
        str(path),
        "-vf",
        "fps=8,scale=320:180:flags=area,format=rgb24",
        "-frames:v",
        "481",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=90)
    require(proc.returncode == 0, "cannot decode marker footage")
    n, tail = divmod(len(proc.stdout), SIZE[0] * SIZE[1] * 3)
    require(not tail and 6 <= n <= 480, "use an uncut clip of 0.75–60 seconds")
    images = np.frombuffer(proc.stdout, dtype=np.uint8).reshape((-1, SIZE[1], SIZE[0], 3))
    return centroids(images)


def centroids(images):
    points = []
    for rgb in images:
        r, g, b = rgb.astype(np.int16).transpose(2, 0, 1)
        ys, xs = np.nonzero((r > 120) & (r - g > 68) & (r - b > 64) & (g < 150) & (b < 150))
        if not 5 <= len(xs) <= 600 or np.ptp(xs) > 32 or np.ptp(ys) > 32:
            points.append(None)
            continue
        points.append([round(float(xs.mean()), 2), round(float(ys.mean()), 2)])
    return points


def timing(points, calibration):
    """Return a frame interval, or a specific request instead of an imputed event."""
    require(
        set(calibration) == {"go_s", "x_200_fraction", "direction"},
        "calibration requires go_s, x_200_fraction and direction",
    )
    x = calibration["x_200_fraction"]
    require(
        type(x) in (float, int) and 0.05 < x < 0.95 and calibration["direction"] in ("left", "right"),
        "invalid marker line",
    )
    go = calibration["go_s"]
    require(type(go) in (float, int) and 0 <= go < (len(points) - 4) / FPS, "invalid GO time")
    start = int(round(FPS * go))
    sign = 1 if calibration["direction"] == "right" else -1
    trajectory = points[start : start + 81]
    valid = [p for p in trajectory if p is not None]
    result = {
        "sample_hz": FPS,
        "visible": len(valid),
        "frames": len(trajectory),
        "calibration": calibration,
        "points_px": trajectory,
        "approach_frame": None,
        "flags": [],
    }
    if len(valid) < 0.92 * len(trajectory) or trajectory[0] is None:
        result["flags"].append("occlusion or multiple red regions")
        return result
    if any(abs(q[0] - p[0]) > 65 for p, q in zip(valid, valid[1:])):
        result["flags"].append("track discontinuity")
        return result
    line = SIZE[0] * x
    if sign * (trajectory[0][0] - line) > -3:
        result["flags"].append("GO must precede the marker")
        return result
    for i, (p, q) in enumerate(zip(trajectory, trajectory[1:])):
        if p is None or q is None:
            continue
        if min(sign * (p[0] - line), sign * (q[0] - line)) >= 0:
            if not i or trajectory[i - 1] is None:
                result["flags"].append("missing marker crossing")
                return result
            result["approach_frame"] = i
            # Include half-frame uncertainty from the supplied GO time.
            result["seconds_interval"] = [max(0, i - 1.5) / FPS, (i + 0.5) / FPS]
            return result
    if len(trajectory) == 81 and all(p is not None for p in trajectory[-4:]):
        result.update(approach_frame=80, censored=True)
    else:
        result["flags"].append("no confirmed marker crossing and less than 10 s of evidence")
    return result
