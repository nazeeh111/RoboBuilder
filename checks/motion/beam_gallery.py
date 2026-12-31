"""Spot-check when a tyre enters a marked region of three historical films.

Calibration is an assisted image annotation. Never derive, issue or save a
physical motor command or a trial grade from these measurements.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from checks.motion.unmarked import gallery
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.beam import Beam, geometry, sample
from forge.repair.chassis import HERE
from forge.vision import decoder

LABELS = HERE / "beam-annotations.json"
RESULT = HERE / "beam-gallery.json"


def visible(path):
    proc = subprocess.run(
        [
            *decoder(),
            str(path),
            "-vf",
            "fps=8,scale=320:180:flags=area,format=rgb24",
            "-frames:v",
            "32",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        capture_output=True,
        check=True,
        timeout=100,
    )
    stride = 320 * 180 * 3
    require(len(proc.stdout) == 32 * stride, "incomplete side view")
    return [proc.stdout[i : i + stride] for i in range(0, len(proc.stdout), stride)]


def observed(patches):
    reader = Beam()
    for v in patches:
        if reader.push(v) is not None:
            break
    require(reader.result and len(patches) == reader.result["frame"] + 1, "unexpected samples")
    return {k: reader.result[k] for k in ("frame", "reason")}


def assess(result):
    labels = read(LABELS)["views"]
    require(
        result["labels"] == sha(LABELS)
        and result["sensor"] == sha(ROOT / "forge/repair/beam.py")
        and result["measurements"].keys() == labels.keys() == {"opus", "sol", "sonnet"},
        "wrong views",
    )
    for model, info in labels.items():
        require(sha(ROOT / info["design"]) == info["reference_design_sha256"], "changed geometry reference")
        if model != "sonnet":
            require(geometry(info["geometry"]) == info["strips"], "changed ruler")
        r = result["measurements"][model]
        e = r["event"]
        require(
            r["sha256"] == info["video_sha256"]
            and set(r) == {"sha256", "patches_sha256", "event", "difference_frames", "votes"}
            and e["frame"] + 1 == len(r["votes"])
            and set(e) == {"frame", "reason"},
            "wrong spot check",
        )
        require(
            all(len(t) == 3 and all(type(i) is int for i in t) for t in r["votes"]), "invalid observations"
        )
        delta = e["frame"] - info["hand_frame"] if e["reason"] == "crossing" else None
        require(delta == r["difference_frames"], "wrong error")
        print("CHECK", model, "manual", info["hand_frame"], "observed", e, "delta", delta)


def run(folder):
    measures = {}
    labels = read(LABELS)
    for model, info in labels["views"].items():
        path = gallery(folder, f"ramp-l1-{model}")
        require(sha(path) == info["video_sha256"], "recording mismatch")
        client = Beam()
        patches = []
        for rgb in visible(path):
            patches.append(sample(rgb, info["strips"]))
            if client.push(patches[-1]) is not None:
                break
        e = observed(patches)
        measures[model] = {
            "sha256": sha(path),
            "patches_sha256": digest(patches),
            "votes": client.levels,
            "event": e,
            "difference_frames": e["frame"] - info["hand_frame"] if e["reason"] == "crossing" else None,
        }
    result = {
        "labels": sha(LABELS),
        "sensor": sha(ROOT / "forge/repair/beam.py"),
        "measurements": measures,
        "scope": "Approximate image event in public footage. No physical stop or interaction grade.",
        "physical_result": None,
        "physical_trials": 0,
    }
    assess(result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gallery", required=True, type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/beam-gallery.json")
    args = p.parse_args()
    result = run(args.gallery)
    require(not args.out.exists() or read(args.out) == result, "use a fresh destination")
    if not args.out.exists():
        save(args.out, result)
    if RESULT.exists():
        require(result == read(RESULT), "changed film reading or calibration")
    print("MEASUREMENTS", digest(result))
