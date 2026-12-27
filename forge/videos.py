"""Build and verify video observations for one immutable split at a time."""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np

from .evidence import SITE, dataset, gallery
from .io import STUDY, digest, read, require, save, sha
from .vision import HZ, compare, frames, signals

ROPE = "rope-l1-sonnet"
# Fixed-camera development clips only. At 160x90 the board's top edge starts at this x.
CRESTS = {"ramp-l1-opus": 85, "ramp-l1-sol": 89, "ramp-l1-astra": 94, "ramp-l1-sonnet": 87}


def crossing_window(images, crest):
    """Screen coordinate crossing proxy. Assumes a fixed camera and bright backdrop.

    Report a bracket for the first appearance of the rear silhouette beyond the
    crest. Never subtract a clip timestamp from a real motor command.
    """
    a = images.astype(float)
    background = np.median(a, axis=0)
    mask = (background[None, 12:74] - a[:, 12:74] > 50).sum(axis=1) >= 3
    rear = [int(np.argmax(m)) if m.any() else None for m in mask]
    active = signals(images)["motion_curve"]
    start = next((i for i, value in enumerate(active) if value >= .005), None)
    require(start is not None, "no movement")
    reached = [i for i, x in enumerate(rear) if x is not None and x >= crest]
    if not reached:
        return {"crest_px": crest, "screen_s": None}
    bounds = []
    for px in range(crest-2, crest+3):
        k = next((i for i, x in enumerate(rear) if x is not None and x >= px), None)
        if k is None:
            return {"crest_px": crest, "screen_s": None}
        bounds += [max(0, k-start-2)/HZ, (k-start)/HZ]
    return {"crest_px": crest, "first_motion_frame_interval": [start, start+1],
            "rear_cross_frame_interval": [reached[0]-1, reached[0]], "screen_s": [min(bounds), max(bounds)]}


def observe(directory, case):
    root = Path(directory) / "assets/vid"
    name = case["id"]
    clips = []
    for camera in ("sim", "real"):
        path = root / camera / (name+".mp4")
        require(sha(path) == case[camera + "_sha256"], f"unexpected {camera} clip")
        clips.append(frames(path))
    pair = compare(*clips)
    if name in CRESTS:
        pair["crest"] = crossing_window(clips[1], CRESTS[name])
    if name == ROPE:
        fail = root / "loop" / (name+"-fail.mp4")
        retest = root / "loop" / (name+"-real.mp4")
        proposal = root / "sim" / (name+"-loop.mp4")
        alternate = frames(fail)
        require(alternate.shape == clips[1].shape, "loop original changed length")
        mad = float(np.abs(alternate.astype(float)-clips[1]).mean())
        require(mad < 5, "failure clips may show different tries")
        pair["historical_redesign"] = {
            "source": "gallery loop, independently built by the authors",
            "same_failure_mean_abs_luma": round(mad, 4),
            "sha256": {p.name: sha(p) for p in (fail, retest, proposal)},
            "retest_crossed": True,
            "retest": compare(frames(proposal), frames(retest)),
            "design_sha256": None,
        }
    return pair


def extract(directory, subset):
    """The compact dataset retains measured numbers and identities only."""
    site = gallery(directory)
    rows, _ = dataset(subset)
    result = {}
    for row in rows:
        obs = observe(site, row)
        if row["id"] != ROPE:
            for key in ("sim", "real"):
                del obs[key]["motion_curve"]
        result[row["id"]] = {"pair": digest([row["sim_sha256"], row["real_sha256"]]), **obs}
    return {"subset": subset, "site": SITE, "observations": result}


def load_signals(subset, rows):
    index = read(STUDY / f"motion-{subset}.json")
    require(index["site"] == SITE and index["subset"] == subset, "video index drift")
    result = index["observations"]
    require(set(result) == {r["id"] for r in rows}, "video membership drift")
    for row in rows:
        pair = digest([row["sim_sha256"], row["real_sha256"]])
        require(result[row["id"]]["pair"] == pair, "clip digest mismatch")
    return result


def verify_live(live, recorded):
    """Decoder versions can vary in rounding. Never silently change a measured benchmark."""
    for camera in ("sim", "real"):
        obs, reference = live[camera], recorded[camera]
        require(abs(obs["frames"] - reference["frames"]) <= 1, "clip duration drift")
        for key in ("active_fraction", "motion_span"):
            a, b = obs[key], reference[key]
            require((a is None and b is None) or (a is not None and b is not None and abs(a-b) < .03),
                    f"material change in {camera} {key}")
    if "historical_redesign" in recorded:
        require(live["historical_redesign"]["sha256"] == recorded["historical_redesign"]["sha256"],
                "wrong retest footage")
        verify_live(live["historical_redesign"]["retest"], recorded["historical_redesign"]["retest"])
