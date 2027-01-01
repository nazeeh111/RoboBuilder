"""Recover a single shaft angle from a fixed, uncut, calibrated side view.

The template follows an ordinary visible feature at a constant radius.
No target waveform, colours assigned to objects or outcomes reach the tracker.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from forge.io import require
from forge.vision import decoder

from .task import RAD, exact, number

SIDE = 384
HZ = 50


@dataclass(frozen=True)
class Camera:
    pivot: tuple
    point: tuple
    initial: float
    direction: int
    go: float
    patch: float

    @classmethod
    def parse(cls, d):
        exact(d, ("pivot", "point", "angle_deg", "direction", "go_s", "patch_fraction"))

        def point(name):
            v = d[name]
            require(
                type(v) is list and len(v) == 2 and all(type(a) in (int, float) and 0 <= a <= 1 for a in v),
                name + " must be two fractions of the image dimensions",
            )
            return tuple(v)

        require(type(d["direction"]) is int and d["direction"] in (-1, 1), "direction is +1 or -1")
        return cls(
            point("pivot"),
            point("point"),
            number(d, "angle_deg", -180, 180),
            d["direction"],
            number(d, "go_s", 0, 120),
            number(d, "patch_fraction", 0.009, 0.15),
        )


def frames(path, go, duration):
    """Keep the source aspect ratio. Bound file access, output shape, duration and decode time."""
    path = Path(path).resolve(strict=True)
    require(
        path.is_file() and path.suffix.lower() == ".mp4" and path.stat().st_size <= 512 * 1024**2,
        "use one local MP4 up to 512 MiB",
    )
    require(0 <= go <= 120 and 0 <= duration <= 8, "invalid clip interval")
    cmd = decoder()
    cmd[2] = "info"
    require(cmd[-1] == "-i", "unexpected decoder")
    n = int(np.ceil(duration * HZ - 1e-9)) + 1
    vf = f"fps={HZ},scale={SIDE}:{SIDE}:force_original_aspect_ratio=decrease:flags=area,format=rgb24"
    # The container must be MP4, even when a file is renamed.
    cmd = cmd[:-1] + [
        "-f",
        "mov",
        "-ss",
        f"{go:.6f}",
        "-i",
        str(path),
        "-an",
        "-sn",
        "-map",
        "0:v:0",
        "-vf",
        vf,
        "-frames:v",
        str(n),
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    p = subprocess.run(cmd, capture_output=True, timeout=90, check=False)
    spec = p.stderr.rsplit(b"Output #0, rawvideo", 1)[-1]
    size = re.search(rb"Video: rawvideo[^\n]*?, (\d+)x(\d+)[, ]", spec)
    require(p.returncode == 0 and size, "cannot decode video. Use a local MP4 with square pixels and FFmpeg")
    w, h = map(int, size.groups())
    require(
        max(w, h) == SIDE and min(w, h) >= 96 and len(p.stdout) == n * w * h * 3,
        "expected an uncut view covering the task and one extra frame",
    )
    return np.frombuffer(p.stdout, np.uint8).reshape(n, h, w, 3)


@dataclass
class Track:
    angle: np.ndarray
    confidence: np.ndarray
    distance: float
    hz: int = HZ
    edge_fraction: float = 0.0

    def report(self):
        valid = np.isfinite(self.angle)
        return {
            "sample_hz": self.hz,
            "visible": int(valid.sum()),
            "total": len(valid),
            "radius_px": round(self.distance, 2),
            "radial_boundary_fraction": round(float(self.edge_fraction), 4),
            "angle_deg": [round(x, 4) if ok else None for x, ok in zip(self.angle, valid, strict=True)],
            "confidence": [round(float(x), 4) for x in self.confidence],
        }

    def positions(self, time):
        # Resample between adjacent detections only. Never hallucinate a hidden stall.
        require(
            self.edge_fraction < 0.28, "apparent radius changed too much. Check the pivot and camera angle"
        )
        valid = np.flatnonzero(np.isfinite(self.angle))
        require(
            valid.size and valid[0] == 0 and valid.size >= len(self.angle) * 0.72,
            "feature too often lost. Re-select a clear bolt or tip, or supply logged angles",
        )
        age = np.minimum.reduce([abs(time - v / self.hz) for v in valid])
        require(max(age) < 0.101, "more than 0.1 s from any detection. Supply a clear recording")
        x = np.interp(time, valid / self.hz, self.angle[valid]) * RAD
        x[age > 0.75 / self.hz] = np.nan
        require(np.isfinite(x).mean() >= 0.65, "fragmented motion. Supply logged angles")
        return x


def track(images, camera, limits, *, hz=HZ):
    """Search a ring in the image, with a rotating first-frame template.

    Re-detect globally after a miss. The motion gate is a speed ceiling, not
    a command prior. A second distant match or a weak patch is missing data.
    """
    require(
        images.ndim == 4 and images.shape[-1] == 3 and images.dtype == np.uint8 and len(images) > 0,
        "invalid decoded frames",
    )
    a, b = np.asarray(limits, float) / RAD
    n, h, w, _ = images.shape
    require(
        -180.001 <= a <= camera.initial <= b <= 180.001 and 1 <= hz <= 120, "initial angle outside travel"
    )
    center = np.asarray(camera.pivot) * [w, h] - 0.5
    delta = (np.asarray(camera.point) - camera.pivot) * [w, h]
    radius = float(np.linalg.norm(delta))
    require(radius >= 24, "choose a point at least 24 px from the shaft, after resizing")
    half = max(4, camera.patch * max(w, h))
    require(half < 0.48 * radius, "select a smaller feature, farther from the pivot")
    theta = np.arctan2(delta[0], delta[1])
    step = max(0.12, min(0.65, 30 / radius))
    angles = (
        camera.initial
        + np.arange(int(np.ceil((a - camera.initial) / step)), int(np.floor((b - camera.initial) / step)) + 1)
        * step
    )
    # Perspective and an imperfect pivot move the endpoint slightly in radius.
    # Search an annulus, penalize radial excursions and report persistent drift.
    offsets = np.array([0.0, -0.013, 0.013, -0.026, 0.026]) * radius
    rings = len(offsets)
    angles = np.tile(angles, (rings, 1))
    phi = (theta + camera.direction * RAD * (angles - camera.initial)).ravel()
    along = np.broadcast_to((radius + offsets)[:, None], angles.shape).reshape(-1, 1)
    angles = angles.ravel()
    sn, cs = np.sin(phi)[:, None], np.cos(phi)[:, None]
    coords = np.linspace(-half, half, 11)
    dx, dy = [x.ravel() for x in np.meshgrid(coords, coords)]
    x = np.rint(center[0] + sn * (along + dy) + cs * dx).astype(int)
    y = np.rint(center[1] + cs * (along + dy) - sn * dx).astype(int)
    visible = (x >= 0) & (y >= 0) & (x < w) & (y < h)
    pixels = (np.clip(y, 0, h - 1) * w + np.clip(x, 0, w - 1)).astype(np.int32)
    first = np.argmin(abs(angles - camera.initial))
    mask = visible[first]
    require(mask.mean() >= 0.60, "initial feature is clipped. Choose a smaller patch")
    template = images[0].reshape(-1, 3)[pixels[first, mask]].astype(np.float32)
    contrast = np.sqrt(np.mean(np.var(template, axis=0)))
    require(contrast >= 12, "feature lacks contrast. Include a visible edge in the patch")
    use = visible[:, mask].mean(axis=1) >= 0.86
    pattern = pixels[:, mask]
    weights = visible[:, mask].astype(np.float32)
    penalties = np.repeat(np.array([0, 0.012, 0.012, 0.032, 0.032]), len(angles) // rings)
    boundaries = np.zeros(n, dtype=bool)
    values = np.full(n, np.nan)
    confidences = np.zeros(n)
    values[0], confidences[0] = camera.initial, 1
    last = 0
    for i in range(1, n):
        if np.array_equal(images[i], images[i - 1]):
            values[i], confidences[i] = values[i - 1], confidences[i - 1]
            boundaries[i] = boundaries[i - 1]
            if np.isfinite(values[i]):
                last = i
            continue
        reach = min(360, 4 + 860 * (i - last) / hz)
        ids = np.flatnonzero(use & (abs(angles - values[last]) <= reach))
        if not len(ids):
            continue
        patches = images[i].reshape(-1, 3)[pattern[ids]].astype(np.float32)
        # Bound the influence of glare and compare in the object's frame.
        difference = np.minimum(abs(patches - template), 100)
        costs = (
            np.einsum("abc,ab->a", difference, weights[ids]) / (3 * weights[ids].sum(axis=1) * (contrast + 4))
            + penalties[ids]
        )
        j = int(costs.argmin())
        best = angles[ids[j]]
        distant = abs(angles[ids] - best) > max(4, half * 0.75 / radius / RAD)
        rival = np.min(costs[distant], initial=1.0)
        confidence = min(
            1.0, max(0.0, 1 - float(costs[j])), max(0.0, float((rival - costs[j]) / (rival + 0.015)))
        )
        confidences[i] = confidence
        if confidence < 0.18:
            continue
        # Quadratic subpixel estimate, clipped to the winning pixel.
        if (
            0 < j < len(costs) - 1
            and ids[j + 1] - ids[j - 1] == 2
            and abs(angles[ids[j + 1]] - angles[ids[j - 1]]) <= 2.1 * step
        ):
            c, d, e = costs[j - 1 : j + 2]
            best += step * np.clip(0.5 * (c - e) / max(c + e - 2 * d, 1e-6), -0.5, 0.5)
        values[i] = best
        boundaries[i] = penalties[ids[j]] > 0.02
        last = i
    return Track(values, confidences, radius, hz, float(boundaries.sum() / np.isfinite(values).sum()))


def recover(path, meta, rig):
    camera = Camera.parse(meta)
    view = frames(path, camera.go, rig.duration)
    result = track(view, camera, rig.limits)
    return result.positions(rig.time), result.report()
