"""Observe one film of the original mechanism. No redesign or comparative outcome is opened here."""

from __future__ import annotations

import argparse
from pathlib import Path

from checks.motion.cause_probe import HERE, PARENT, ROOT, source
from checks.motion.locate_test import track
from checks.motion.unmarked import DEV, frames, gallery
from forge.cause import motion
from forge.io import digest, read, require, save, sha

MEASURE = HERE / "launch.json"
READERS = (
    "checks/motion/cause_observe.py",
    "checks/motion/locate_test.py",
    "checks/motion/locate.cjs",
    "checks/motion/unmarked.py",
    "forge/viewer/repair/hubs.js",
    "forge/viewer/repair/locate.js",
)


def record(traces):
    return {
        "video": next(
            v["sha256"]
            for v in read(ROOT / "study/media.json")["media"]
            if v["path"] == f"assets/vid/real/{PARENT}.mp4"
        ),
        "design": sha(source("original")),
        "readers": {p: sha(ROOT / p) for p in READERS},
        "rate_hz": 12,
        "start": DEV[PARENT],
        "scope": "Fixed-view image displacement. Numbered take and physical GO unknown.",
        "tracks": traces,
        "movement": motion(traces),
        "sensitivity": [motion(traces, e)["peak_range"] for e in range(5)],
    }


def verify(data):
    traces = data["tracks"]
    require(
        all(len(x) == 84 and x[0] == DEV[PARENT] for x in traces.values()), "source pair or coverage drift"
    )
    require(record(traces) == data, "changed camera or readings")
    return data["movement"]


def observe(root, out):
    path = gallery(root, PARENT)
    samples = frames(path, 84)
    raw = track(samples, DEV[PARENT])
    observed = {k: [r and r["points"] for r in series] for k, series in raw.items()}
    data = record(observed)
    info = verify(data)
    require(data["video"] == sha(path), "wrong recording")
    if MEASURE.exists():
        require(read(MEASURE) == data, "different pixels or decoder. Preserve the original readings")
    require(not out.exists() or read(out) == data, "different prior outputs")
    if not out.exists():
        save(out, data)
    print("ROPE IMAGE", digest(data), info["peak_range"], "missing", len(info["gaps"]), data["sensitivity"])
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gallery", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "out/launch.json")
    args = parser.parse_args()
    observe(args.gallery, args.out)
