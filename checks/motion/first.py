"""Preregistered new settings. Only this evaluator draws the hidden nuisance factors."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from random import Random

from checks.motion.records import emit
from checks.motion.render import capture
from checks.motion.rig import run
from forge.io import ROOT, digest, read, require, save, sha
from forge.physics import Conditions
from forge.repair.chassis import FRAMES, HERE
from forge.repair.menu import catalogue
from forge.repair.surfaces import NEW, Drawing

SEEDS = (117, 283, 419)
LOWER = (0.56, 0.72, 0.0, 0.018, 260.0)
UPPER = (1.04, 1.18, 0.120, 0.062, 350.0)


def settings():
    for surface in NEW:
        stream = Random("bb3/motion/" + surface)
        columns = []
        for lo, hi in zip(LOWER, UPPER, strict=True):
            values = [lo + (hi - lo) * (i + stream.random()) / 16 for i in range(16)]
            stream.shuffle(values)
            columns.append(values)
        for i, (mu, power, delay, drag, length) in enumerate(zip(*columns, strict=True)):
            drawing = Drawing(surface, length)
            for j, seed in enumerate(SEEDS):
                key = f"{surface}/{i:02d}/{seed}"
                rng = Random("bb3/place/" + key)
                condition = Conditions(
                    grip=mu, power=power, delay=delay, drag=drag, shift=rng.uniform(-0.005, 0.005)
                )
                placement = (rng.uniform(-0.008, 0.008), math.radians(rng.uniform(-3.0, 3.0)))
                yield key, drawing, condition, placement, i + j


def schedule(menu):
    pool = {h: sorted(k for k, v in menu.items() if v["chassis"] == h) for h in FRAMES}
    for key, draw, condition, placement, index in settings():
        for frame, options in pool.items():
            if len(options) < 2:
                continue
            yield key + "/" + frame, options[index % len(options)], draw, condition, placement


def check(clips, menu):
    expected = {}
    for name, key, drawing, _, _ in schedule(menu):
        expected[name] = key
        row = clips[name]
        require(
            (row["surface"], row["landing_mm"], row["start"]) == (drawing.surface, drawing.landing_mm, key),
            "wrong assigned first attempt",
        )
        require(row["design_sha256"] == menu[key]["sha256"], "first design drift")
        require(len(row["video_sha256"]) == 64 and 6 <= len(row["poses"]) <= 49, "incomplete first record")
        require(
            row["first_result"] in ("pass", "stall", "timeout", "rollback", "overrun", "tip", "edge", "drop"),
            "missing first verdict",
        )
        require(
            (row["flags"] and not row["decoded"])
            or (
                len(row["poses"]) == len(row["decoded"])
                and all(abs(p[0] - x) <= 1 for p, x in zip(row["poses"], row["decoded"], strict=True))
            ),
            "unreliable tracking",
        )
    require(set(clips) == expected.keys(), "unregistered setting")
    return True


def first(folder):
    require(not folder.exists(), "use a new run directory")
    menu = catalogue("new")
    clips = {}
    # No other candidate is run here. No replay of stored full outcome tables.
    for name, key, drawing, condition, placement in schedule(menu):
        initial, poses = run(menu[key], drawing, condition, placement=placement)
        video = folder / (name + "-SIM.mp4")
        obs = capture(video, drawing, menu[key]["model"], poses)
        clips[name] = {
            "start": key,
            "design_sha256": menu[key]["sha256"],
            "surface": drawing.surface,
            "landing_mm": drawing.landing_mm,
            "poses": poses,
            "decoded": list(obs.x),
            "flags": list(obs.flags),
            "video_sha256": sha(video),
            "first_result": initial["reason"],
        }
        if len(clips) % 36 == 0:
            print("FILMED", len(clips), flush=True)
    check(clips, menu)
    return clips


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "out/motion-test")
    parser.add_argument("--simulate", action="store_true")
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    if args.simulate:
        clips = first(args.out)
        save(args.out / "first.json", clips)
    else:
        clips = read(HERE / "first.json")
        check(clips, catalogue("new"))
    if args.export:
        emit("first", clips)
    print("START_DIGEST", digest(clips), len(clips))
