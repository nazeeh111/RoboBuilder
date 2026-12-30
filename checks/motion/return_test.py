"""Fresh two-point measurement. The image process receives only pixels and authorized anchors."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from checks.motion.brake import shuffled
from checks.motion.hub_test import Store
from checks.motion.landmark_test import build
from checks.motion.records import emit
from checks.motion.slope_gate import INITIAL, draft
from checks.motion.unmarked import frames, gallery
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.chassis import HERE

SLOPES = (210, 235, 275, 315)
FRAMES = ("G104", "J96")
BOUNDS = [(0.94, 1.11), (0, 0.095), (-0.001, 0.001)]
CLIPS = (
    "gap-l1-astra",
    "gap-l1-sol",
    "gapdrop-l2-sonnet",
    "gapdrop-l2-opus",
    "wall-l1-sonnet",
    "wall-l1-sol",
    "bridge-l3-astra",
    "bridge-l3-opus",
)
SOURCE = HERE / "return-annotations.json"
LEDGER = HERE / "return-sim.json"
READINGS = HERE / "return-gallery.json"
SCRIPT = ROOT / "checks/motion/return_track.cjs"


def lock():
    return {
        p: sha(ROOT / p)
        for p in (
            "study/motion/RETURN_PLAN.md",
            "checks/motion/return_test.py",
            "checks/motion/return_track.cjs",
            "checks/motion/hub_test.py",
            "checks/motion/landmark_test.py",
            "checks/motion/slope_gate.py",
            "checks/motion/unmarked.py",
            "forge/viewer/repair/hubs.js",
            "forge/viewer/repair/return.js",
            "robobuilder/sim/params/learned.json",
        )
    }


def plan():
    items = {}
    for s in SLOPES:
        d = dimensions_open(s)
        for i, row in enumerate(shuffled(3, "return-v1/" + str(s), BOUNDS)):
            for name in FRAMES:
                items[f"{s}/{i}/{name}"] = {**d, "first": list(row), "mirror": bool(i % 2), "frame": name}
    return items


def dimensions_open(s):
    from robobuilder.core.obstacles import final_ramp_geometry

    d = final_ramp_geometry(s / 10)
    return {"angle": s / 10, "crest_mm": round(1000 * d["plateau_x_m"], 3)}


def track(images, anchors):
    require(tuple(images.shape[1:]) == (270, 480) and images.dtype == np.uint8, "wrong frame format")
    actual = subprocess.run(
        ["node", str(SCRIPT), json.dumps(anchors)],
        cwd=ROOT,
        input=images.tobytes(),
        capture_output=True,
        check=False,
        timeout=420,
    )
    require(not actual.returncode, actual.stderr.decode()[-700:])
    records = json.loads(actual.stdout)
    require(set(records) == {"original", "review"}, "missing method")
    for result in records.values():
        require(
            set(result) == {"forward", "backward", "both"}
            and all(len(v) == len(images) for v in result.values()),
            "incomplete pass",
        )
    return records


def simulate(out, s):
    data = {"lock": lock(), "settings": digest(plan()), "cases": {}}
    for k, item in plan().items():
        if not k.startswith(str(s) + "/"):
            continue
        _, p = draft(item["frame"], INITIAL, out / k)
        sim = build(p, item, "first")
        store = Store(sim, item["mirror"])
        sim.record = store
        try:
            r = sim.run(t_max=4.025, stop_on_result=False, fps=120)
        finally:
            store.camera.close()
        x = np.asarray(store.images, dtype=np.int32)
        require(len(x) >= 2 and len(x) == len(store.truth), "insufficient frames")
        gray = ((77 * x[:, :, :, 0] + 150 * x[:, :, :, 1] + 29 * x[:, :, :, 2] + 128) >> 8).astype(np.uint8)
        anchors = {"first": store.truth[0], "end": store.truth[-1]}
        result = track(gray, anchors)
        data["cases"][k] = {
            "design": sha(p),
            "mirror": item["mirror"],
            "anchors": anchors,
            "points": store.truth,
            "records": result,
            "border": store.done,
            "diverged": bool(r["diverged"]),
        }
        print("MEASURE", k, len(gray), flush=True)
    save(out / "return.json", data)
    emit("return-views", data)


def indices(n):
    return sorted({*range(0, n, 6), n - 1})


def physical(root, out):
    ann = read(SOURCE)
    require(ann["keys"] == list(CLIPS) and set(ann["views"]) == set(CLIPS), "different recordings")
    records = {"lock": lock(), "annotation": sha(SOURCE), "cases": {}}
    for key in CLIPS:
        path = gallery(root, key)
        images = frames(path, 37)
        marks = ann["views"][key]
        require(
            marks["sha256"] == sha(path)
            and marks["indices"] == indices(len(images))
            and len(marks["pairs"]) == len(marks["indices"]),
            "wrong annotation clock",
        )
        anchors = {"first": marks["pairs"][0], "end": marks["pairs"][-1]}
        result = track(images, anchors)
        records["cases"][key] = {
            "sha256": sha(path),
            "anchors": anchors,
            "length": len(images),
            "records": result,
        }
        print("MEASURE", key, len(images), flush=True)
    require(not out.exists() or read(out) == records, "choose a new output")
    if not out.exists():
        save(out, records)
    if READINGS.exists():
        require(records == read(READINGS), "physical trace differs. Compare decoding versions.")
    print("PHYSICAL MEASUREMENTS", len(records["cases"]), digest(records))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--angle", type=int, choices=SLOPES)
    src.add_argument("--gallery", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.gallery:
        physical(a.gallery, a.out or ROOT / "out/return-gallery.json")
    else:
        simulate(a.out or ROOT / "out/return-sim" / str(a.angle), a.angle)
