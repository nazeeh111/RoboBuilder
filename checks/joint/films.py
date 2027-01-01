"""Check camera measurements against a separately segmented feature and forecast unseen motion.

Use only the three named recordings, kept outside the distribution. No fit in
this file feeds the mechanism planner. An image proxy is not an encoder.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from forge.io import require, save, sha
from forge.joint.camera import HZ, RAD, Camera, frames, track

# Calibration in the 384 px preview at 3 seconds. First frame only.
SOURCES = {
    "livre": (
        "31283470095bbd3f8c43139d294601ad73d64a9ee7563badcfe45d87b55c5f43",
        (384, 256),
        (208, 8),
        (215.7, 148.2),
        0.018,
    ),
    "trena": (
        "cc9647c9afa2e88f0db44928f92aae2ba249d8b5e3f2cae0d2b53d4051a759b5",
        (384, 250),
        (161.5, 4),
        (147, 241),
        0.023,
    ),
    "trena_vertical": (
        "758cd02245152cc3e0f5445c92c52b6b7126035d8bbe3766c6ba53f64040157c",
        (288, 384),
        (139, 6),
        (214, 330),
        0.035,
    ),
}


def reference(images, pivot, radius):
    """Colour centre, independent of the tracker's appearance and trajectory."""
    xy = []
    for image in images:
        r, g, b = image.astype(np.int16).transpose(2, 0, 1)
        y, x = np.nonzero((r - g > 28) & (g - b > 20) & (r > 155) & (r > 1.23 * g))
        dx, dy = x + 0.5 - pivot[0], y + 0.5 - pivot[1]
        use = (abs(np.hypot(dx, dy) - radius) < 0.17 * radius) & (dy > 0)
        if use.sum() < 16 or max(np.ptp(x[use]), np.ptp(y[use])) > 36:
            xy.append(np.nan)
        else:
            xy.append(np.arctan2(dx[use].mean(), dy[use].mean()) / RAD)
    return np.array(xy)


def guess(t, positions):
    """Identify a damped oscillator from the first 4 s only, including any constant zero shift."""
    finite = np.isfinite(positions)
    if finite.sum() < 3 * HZ:
        return None
    best, predicted = np.inf, None
    x = t[: len(positions)][finite]
    y = positions[finite]
    for gamma in (0.0, 0.024, 0.06, 0.12, 0.22):
        w = np.arange(2.1, 6.205, 0.005)
        e = np.exp(-gamma * x)
        a = np.stack(
            [np.sin(w[:, None] * x) * e, np.cos(w[:, None] * x) * e, np.ones((len(w), len(x)))], axis=-1
        )
        b = a.swapaxes(1, 2)
        coef = np.linalg.solve(b @ a, (b @ y)[..., None])
        cost = ((a @ coef)[..., 0] - y) ** 2
        j = cost.sum(axis=1).argmin()
        err = cost[j].sum()
        if err < best:
            best = err
            u, v, c = coef[j, :, 0]
            predicted = c + np.exp(-gamma * t) * (u * np.sin(t * w[j]) + v * np.cos(t * w[j]))
    return predicted


def measure(name, path):
    sig, shape, pivot, point, patch = SOURCES[name]
    require(sha(path) == sig, "different recording")
    movie = frames(path, 3, 8)
    px, py = np.array(point) - pivot
    cam = Camera(
        tuple(np.array(pivot) / shape), tuple(np.array(point) / shape), np.arctan2(px, py) / RAD, 1, 3, patch
    )
    # No trajectory or colour labels until after the forecast.
    t = np.arange(len(movie)) / HZ
    mid = len(t) // 2
    first = track(movie[:mid], cam, [-0.88, 0.88])
    y = guess(t, first.angle)
    view = track(movie, cam, [-0.88, 0.88])
    require(np.array_equal(view.angle[:mid], first.angle, equal_nan=True), "lookahead")
    ref = reference(movie, cam.pivot * np.array(movie.shape[1:3][::-1]), view.distance)
    err = abs(ref - view.angle)
    stats = {
        "frames": len(t),
        "reference": int(np.isfinite(ref).sum()),
        "matched": int(np.isfinite(err).sum()),
        "seen": int(np.isfinite(view.angle).sum()),
    }
    try:
        view.positions(np.arange(801) * 0.01)
        stats["admitted"] = True
    except ValueError:
        stats["admitted"] = False
    if stats["matched"]:
        stats["angle_mae_deg"] = round(float(np.nanmean(err)), 4)
        stats["angle_max_deg"] = round(float(np.nanmax(err)), 4)
    if y is not None and np.isfinite(ref[mid:]).any():
        last = first.angle[np.isfinite(first.angle)][-1]
        stats["future_n"] = int(np.isfinite(ref[mid:]).sum())
        stats["future_mae_deg"] = round(float(np.nanmean(abs(y[mid:] - ref[mid:]))), 4)
        stats["constant_mae_deg"] = round(float(np.nanmean(abs(last - ref[mid:]))), 4)
    if name == "livre":
        wrong = track(movie[:301], Camera((0.501, 0.03), (0.561, 0.579), 9, 1, 3, 0.029), [-1.0, 1.0])
        try:
            wrong.positions(np.arange(601) * 0.01)
        except ValueError:
            stats["bad_pivot_rejected"] = True
        else:
            stats["bad_pivot_rejected"] = False
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("videos", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    require(not a.out.exists(), "new file required")
    rows = {}
    for name in SOURCES:
        rows[name] = measure(name, a.videos / f"pendulo_{name}.mp4")
        print(name, rows[name], flush=True)
    save(a.out, rows)
