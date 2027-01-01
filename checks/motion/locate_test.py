"""Same input to both readers. Only approximate annotations and measured coordinates are published."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from checks.motion.approach_gate import BASE, FRAMES, machine
from checks.motion.beam_record import deposit
from checks.motion.brake import shuffled
from checks.motion.hub_test import Store
from checks.motion.landmark_test import build
from checks.motion.records import emit
from checks.motion.return_test import BOUNDS, dimensions_open, indices
from checks.motion.unmarked import frames, gallery
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.repair.chassis import HERE

SOURCE = HERE / "locate-annotations.json"
VIEWS = HERE / "locate-gallery.json"
LEDGER = HERE / "locate-sim.json"
ANGLES = (191, 234, 287, 334)
CLIPS = (
    "bumps-l1-astra",
    "bumps-l1-opus",
    "bridge-l2-sol",
    "bridge-l2-sonnet",
    "seesaw-l2-astra",
    "seesaw-l2-sonnet",
    "rope-l2-opus",
    "rope-l2-sol",
    "gap-l2-astra",
    "gap-l2-sonnet",
    "gapdrop-l3-astra",
    "gapdrop-l3-sol",
)
METHODS = ("original", "search")
SOURCES = (
    "study/motion/LOCATE_PLAN.md",
    "checks/motion/locate_test.py",
    "checks/motion/locate.cjs",
    "checks/motion/locate_controls.cjs",
    "checks/motion/approach_gate.py",
    "checks/motion/hub_test.py",
    "checks/motion/landmark_test.py",
    "checks/motion/return_test.py",
    "checks/motion/unmarked.py",
    "checks/motion/online.py",
    "checks/motion/brake.py",
    "forge/viewer/repair/hubs.js",
    "forge/viewer/repair/locate.js",
    "robobuilder/sim/params/learned.json",
)


def lock():
    return {name: sha(ROOT / name) for name in SOURCES}


def plan():
    result = {}
    for angle in ANGLES:
        for i, row in enumerate(shuffled(4, "locate-v1/" + str(angle), BOUNDS)):
            for frame in FRAMES:
                result[f"{angle}/{i}/{frame}"] = {
                    **dimensions_open(angle),
                    "first": list(row),
                    "mirror": bool(i % 2),
                    "frame": frame,
                }
    return result


def track(images, pair):
    require(images.dtype == np.uint8 and images.shape[1:] == (270, 480) and len(images) > 0, "wrong view")
    task = subprocess.run(
        ["node", str(ROOT / "checks/motion/locate.cjs"), json.dumps(pair, allow_nan=False)],
        cwd=ROOT,
        input=images.tobytes(),
        capture_output=True,
        check=False,
        timeout=600,
    )
    require(task.returncode == 0, task.stderr.decode(errors="replace")[-500:])
    results = json.loads(task.stdout)
    require(
        results.keys() == set(METHODS) and all(len(r) == len(images) for r in results.values()),
        "missing observations",
    )
    return results


def simulate(home, angle):
    data = {"lock": lock(), "settings": digest(plan()), "cases": {}}
    for key, item in plan().items():
        if not key.startswith(str(angle) + "/"):
            continue
        p = machine(item["frame"], BASE, home / key)
        sim = build(p, item, "first")
        store = Store(sim, item["mirror"])
        sim.record = store
        try:
            r = sim.run(t_max=4.025, stop_on_result=False, fps=120)
        finally:
            store.camera.close()
        rgb = np.asarray(store.images, dtype=np.int32)
        require(len(rgb) == len(store.truth) and len(rgb) > 0, "empty view")
        samples = ((77 * rgb[:, :, :, 0] + 150 * rgb[:, :, :, 1] + 29 * rgb[:, :, :, 2] + 128) >> 8).astype(
            np.uint8
        )
        records = track(samples, store.truth[0])
        data["cases"][key] = {
            "design": sha(p),
            "n": len(rgb),
            "mirror": item["mirror"],
            "points": store.truth,
            "records": records,
            "border": store.done,
            "diverged": bool(r["diverged"]),
        }
        print("MEASURE", key, len(rgb), flush=True)
    emit("locate", data)


def inspect(root, out):
    require(
        subprocess.check_output(["git", "show", "HEAD:study/motion/locate-annotations.json"], cwd=ROOT)
        == SOURCE.read_bytes(),
        "commit landmarks first",
    )
    marked = read(SOURCE)
    require(marked["keys"] == list(CLIPS) and marked["views"].keys() == set(CLIPS), "wrong video selection")
    data = {"lock": lock(), "labels_sha256": sha(SOURCE), "cases": {}}
    for name in CLIPS:
        path = gallery(root, name)
        gray = frames(path, 37)
        v = marked["views"][name]
        checkpoints = indices(len(gray))
        require(
            sha(path) == v["sha256"] and v["indices"] == checkpoints and len(v["pairs"]) == len(checkpoints),
            "wrong local gallery sampling",
        )
        data["cases"][name] = {
            "sha256": sha(path),
            "n": len(gray),
            "records": track(gray, v["pairs"][0]),
        }
        print("MEASURE", name, len(gray), flush=True)
    require(not out.exists() or read(out) == data, "choose a new path")
    if not out.exists():
        save(out, data)
    if VIEWS.exists():
        require(read(VIEWS) == data, "different measurements. Check FFmpeg and Node versions")
    print("GALLERY MEASUREMENTS", len(data["cases"]), digest(data))


def merge(folder):
    data = {"lock": lock(), "settings": digest(plan()), "cases": {}}
    for a in ANGLES:
        entry = read(folder / f"locate-{a}.json")
        require(
            entry["lock"] == data["lock"]
            and entry["settings"] == data["settings"]
            and set(entry["cases"]) == {k for k in plan() if k.startswith(str(a) + "/")},
            "changed acquisition",
        )
        data["cases"].update(entry["cases"])
    require(data["cases"].keys() == plan().keys(), "incomplete view set")
    deposit(LEDGER, encode(data) + b"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--angle", choices=ANGLES, type=int)
    g.add_argument("--merge", type=Path)
    g.add_argument("--gallery", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/locate-gallery.json")
    args = p.parse_args()
    if args.angle:
        simulate(ROOT / "out/locate" / str(args.angle), args.angle)
    elif args.merge:
        merge(args.merge)
    else:
        inspect(args.gallery, args.out)
