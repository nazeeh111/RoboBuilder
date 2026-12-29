"""Prospective wheel-only test on the part-resolved spatial judge."""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from random import Random

from checks.motion.contact import geometry, refined
from checks.motion.first import SEEDS
from checks.motion.records import emit
from checks.motion.render import capture
from checks.motion.rig import run
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.physics import Conditions
from forge.repair.chassis import HERE
from forge.repair.geometry import FAMILIES, Profile
from forge.repair.section import sections
from forge.repair.wheels import AXLES, catalogue

PUBLIC = ("io.py", "repair/geometry.py", "repair/policy.py", "repair/video.py", "repair/wheel_worker.py")


def settings():
    for surface, (low, high) in FAMILIES.items():
        rng = Random("geometry-v1/" + surface)
        cols = []
        for a, b in ((low, high), (0.60, 1.04), (0.74, 1.16), (0, 0.11), (0.018, 0.06), (265, 350)):
            col = [a + (b - a) * (i + rng.random()) / 12 for i in range(12)]
            rng.shuffle(col)
            cols.append(col)
        for i, (size, mu, power, delay, drag, length) in enumerate(zip(*cols, strict=True)):
            for j, seed in enumerate(SEEDS):
                key = f"{surface}/{i:02d}/{seed}"
                start = Random("geometry-placement/" + key)
                c = Conditions(
                    grip=mu, power=power, delay=delay, drag=drag, shift=start.uniform(-0.005, 0.005)
                )
                place = (start.uniform(-0.008, 0.008), math.radians(start.uniform(-3, 3)))
                yield key, Profile(surface, size, length), c, place, i + j


def schedule(menu):
    initial = {k: sorted(t for t, v in menu.items() if v["chassis"] == k + "-small") for k in AXLES}
    for name, drawing, c, placement, index in settings():
        for frame, programs in initial.items():
            if len(programs) >= 2:
                yield name + "/" + frame, programs[index % len(programs)], drawing, c, placement


def camera(folder, menu):
    require(not folder.exists(), "choose new directory")
    parts = geometry(menu)
    clips = {}
    for name, key, draw, c, placement in schedule(menu):
        entry = menu[key]
        score, poses = run(
            entry,
            draw,
            c,
            placement=placement,
            transform=lambda xml, parts=parts[entry["chassis"]]: refined(xml, parts),
        )
        video = folder / (name + "-SIM.mp4")
        observation = capture(video, draw, entry["model"], poses)
        clips[name] = {
            "start": key,
            "video_sha256": sha(video),
            "decoded": list(observation.x),
            "flags": list(observation.flags),
            "first_result": score["reason"],
            "poses": poses,
            "surface": draw.surface,
            "dimension": draw.dimension,
            "landing_mm": draw.landing_mm,
            "design_sha256": entry["sha256"],
        }
    return clips


def controller():
    return digest({k: sha(ROOT / "forge" / k) for k in PUBLIC})


def propose(clips, menu):
    requests = {}
    for name, key, drawing, _, _ in schedule(menu):
        r = clips[name]
        require(r["start"] == key and menu[key]["sha256"] == r["design_sha256"], "layout drift")
        require(
            (r["surface"], r["landing_mm"], r["dimension"])
            == (drawing.surface, drawing.landing_mm, drawing.dimension),
            "drawing drift",
        )
        requests[name] = {
            "first": key,
            "x": r["decoded"],
            "surface": drawing.surface,
            "dimension": drawing.dimension,
            "landing_mm": drawing.landing_mm,
        }
    require(requests.keys() == clips.keys(), "episode drift")
    order = sorted(requests, key=lambda k: digest(requests[k]))
    shapes = sections()
    data = encode({"menu": menu, "shapes": shapes, "tickets": [requests[k] for k in order]})
    with tempfile.TemporaryDirectory() as tmp:
        for name in PUBLIC:
            dst = Path(tmp) / "forge" / name
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / "forge" / name, dst)
        p = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                "-c",
                "import sys;sys.path.insert(0,'.');from forge.repair.wheel_worker import main;main()",
            ],
            input=data,
            cwd=tmp,
            capture_output=True,
            timeout=3600,
            check=False,
        )
        require(p.returncode == 0, p.stderr.decode(errors="replace")[-720:])
        decisions = json.loads(p.stdout)
    return {
        "code": controller(),
        "pool": digest(menu),
        "sections": digest(shapes),
        "inputs": digest(requests),
        "proposals": dict(zip(order, decisions, strict=True)),
    }


def grade(clips, menu):
    path = HERE / "wheel-picks.json"
    require(
        path.read_bytes()
        == subprocess.check_output(["git", "show", "HEAD:study/motion/wheel-picks.json"], cwd=ROOT),
        "decisions must precede any counterfactual",
    )
    picks = read(path)
    require(controller() == picks["code"] and picks["pool"] == digest(menu), "wheel model drift")
    require(picks["proposals"].keys() == clips.keys(), "missing first attempt")
    parts = geometry(menu)
    results = {"primary": {}, "fine": {}, "picks": digest(picks)}
    for name, key, drawing, c, placement in schedule(menu):
        same = key.split("-")[0] + "-"
        for mode, dt in [("primary", 0.001), ("fine", 0.0005)]:
            if mode == "fine" and int(name.split("/")[2]) != SEEDS[0]:
                continue
            table = {}
            for code, item in sorted(menu.items()):
                if not code.startswith(same):
                    continue
                score, poses = run(
                    item,
                    drawing,
                    c,
                    dt,
                    placement=placement,
                    transform=lambda xml, s=parts[item["chassis"]]: refined(xml, s),
                )
                table[code] = score["reason"]
                if mode == "primary" and code == key:
                    require(
                        clips[name]["poses"] == poses and table[key] == clips[name]["first_result"],
                        "initial drift",
                    )
            results[mode][name] = table
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("camera", "propose", "grade"))
    p.add_argument("--out", type=Path, default=ROOT / "out/wheel-test")
    p.add_argument("--export", action="store_true")
    opts = p.parse_args()
    menu = catalogue()
    if opts.stage == "camera":
        result = camera(opts.out / "clips", menu)
    else:
        clips = read(HERE / "wheel-camera.json")
        result = propose(clips, menu) if opts.stage == "propose" else grade(clips, menu)
    tag = "wheel-" + opts.stage
    save(opts.out / (tag + ".json"), result)
    if opts.export:
        emit(tag, result)
    print(tag, digest(result), flush=True)
