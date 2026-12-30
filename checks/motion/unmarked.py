"""Unmarked paired-feature tracking on local side videos, without outcome access."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from forge.io import ROOT, STUDY, read, require, save, sha
from forge.vision import decoder

DEV = {
    "steps-l1-sol": [[156, 187], [204, 187]],
    "steps-l1-opus": [[37, 174], [125, 175]],
    "ramp-l1-astra": [[59, 208], [94, 208]],
    "rope-l1-sonnet": [[61, 148], [99, 149]],
}


def frames(path, n=121):
    args = [
        *decoder(),
        str(path),
        "-vf",
        "fps=12,scale=480:270:flags=area,format=gray",
        "-frames:v",
        str(n),
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "-",
    ]
    raw = subprocess.run(args, capture_output=True, timeout=110, check=True).stdout
    require(len(raw) and len(raw) % (480 * 270) == 0, "incomplete recording")
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, 270, 480)


def trace(images, anchors):
    require(tuple(images.shape[1:]) == (270, 480) and images.dtype == np.uint8, "wrong image format")
    proc = subprocess.run(
        ["node", str(ROOT / "checks/motion/track.cjs"), json.dumps(anchors)],
        cwd=ROOT,
        input=images.tobytes(),
        capture_output=True,
        timeout=190,
        check=False,
    )
    require(proc.returncode == 0, proc.stderr.decode()[-790:])
    seq = json.loads(proc.stdout)
    require(1 <= len(seq) <= len(images), "wrong observation count")
    return seq


def gallery(root, example):
    hashes = {r["path"]: r["sha256"] for r in read(STUDY / "media.json")["media"]}
    name = f"assets/vid/real/{example}.mp4"
    path = root / name
    require(sha(path) == hashes[name], "unrecognized source")
    return path


def develop(root, out):
    results = {}
    for k, a in DEV.items():
        path = gallery(root, k)
        images = frames(path)
        seq = trace(images, a)
        good = [s for s in seq if s["points"]]
        print(
            "TRACE",
            k,
            len(good),
            len(images),
            [good[i]["points"] for i in range(0, len(good), 12)],
            good[-1],
            seq[-1].get("reason"),
            flush=True,
        )
        results[k] = {"sha256": sha(path), "measured": seq, "n": len(images)}
    save(out, results)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--gallery", required=True, type=Path)
    a.add_argument("--out", type=Path, default=ROOT / "out/unmarked-dev.json")
    opt = a.parse_args()
    develop(opt.gallery, opt.out)
