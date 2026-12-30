"""Independent K-frame experiments. Camera acquisition and scoring are separate jobs."""

from __future__ import annotations

import argparse
import math
import subprocess
import tempfile
from pathlib import Path
from random import Random

from checks.motion.contact import check_inertia, refined
from checks.motion.first import SEEDS
from checks.motion.optics import film, setup
from checks.motion.records import emit
from checks.motion.rig import run
from checks.motion.short_test import isolate, version
from forge.io import ROOT, digest, read, require, save, sha
from forge.physics import Conditions
from forge.repair.board import Board, elevation
from forge.repair.chassis import HERE
from forge.repair.field import FRAMES, catalogue, draft
from forge.repair.section import sections
from forge.repair.solids import dimensions

LIMITS = {"pass": (40, 82), "joint": (8, 18), "cut": (26, 76)}


def drawing(kind, h, length):
    curves = {
        "pass": ((0, 0), (155, h), (245, 0.45 * h), (385, h), (470, h)),
        "joint": ((0, 0), (130, -16), (210, 0), (475, 0)),
        "cut": ((0, 0), (70, 0), (190, -h), (350, 12), (450, 0)),
    }
    return Board("custom", length, curves[kind], ((295, h), (398, 0.6 * h)) if kind == "joint" else ())


def scheduled(menu):
    eligible = [
        f
        for f in FRAMES
        if sum(k.startswith(f + "-large-") and row["approved"] for k, row in menu.items()) >= 2
    ]
    require(eligible, "no eligible schedule")
    serial = 0
    for size in ("small", "large"):
        for kind, limits in LIMITS.items():
            rng = Random("camera-v1/" + size + "/" + kind)
            cols = []
            for low, high in (limits, (0.6, 1.04), (0.74, 1.16), (0, 0.11), (0.018, 0.06), (265, 350)):
                col = [low + (high - low) * (i + rng.random()) / 12 for i in range(12)]
                rng.shuffle(col)
                cols.append(col)
            for i, (h, grip, power, delay, drag, length) in enumerate(zip(*cols, strict=True)):
                board = drawing(kind, h, length)
                for j, seed in enumerate(SEEDS):
                    label = f"{kind}/{i:02d}/{seed}"
                    key = size + "/" + label
                    start = Random("camera-place/" + key)
                    c = Conditions(
                        grip=grip, power=power, delay=delay, drag=drag, shift=start.uniform(-0.005, 0.005)
                    )
                    p = (start.uniform(-0.008, 0.008), math.radians(start.uniform(-3, 3)))
                    settings = setup(key, serial)
                    serial += 1
                    for f in eligible:
                        token = f"{f}-{size}-{(i + j) % 6}"
                        name = f"{kind}/{i + (12 if size == 'large' else 0):02d}/{seed}/{f}"
                        yield name, token, board, c, p, settings


def solver(menu):
    shapes = {}
    verified = set()
    with tempfile.TemporaryDirectory() as tmp:
        for token, item in menu.items():
            _, file = draft(token, Path(tmp) / token)
            require(sha(file) == item["sha256"], "wrong part source")
            if item["chassis"] not in shapes:
                shapes[item["chassis"]] = dimensions(file)

    def trial(token, board, world, place, step=0.001):
        item = menu[token]
        f = item["chassis"]

        def update(xml):
            built = refined(xml, shapes[f])
            if f not in verified:
                check_inertia(xml, built)
                verified.add(f)
            return built

        return run(item, board, world, step, placement=place, transform=update)

    return trial


def camera(menu, folder):
    require(not folder.exists(), "use a fresh path")
    simulate = solver(menu)
    records = {}
    for name, token, d, c, p, config in scheduled(menu):
        score, poses = simulate(token, d, c, p)
        path = folder / (name + "-SIM.mp4")
        obs, estimated = film(path, d, menu[token]["model"], poses, config)
        records[name] = {
            "start": token,
            "drawing": elevation(d),
            "design_sha256": menu[token]["sha256"],
            "first_result": score["reason"],
            "poses": poses,
            "decoded": list(obs.x),
            "flags": list(obs.flags),
            "estimate": list(estimated.x),
            "estimate_flags": list(estimated.flags),
            "calibration": config,
            "video_sha256": sha(path),
        }
        if len(records) % 36 == 0:
            print("FILMED", len(records), flush=True)
    return records


def inputs(menu, clips):
    requests = {}
    for name, k, d, _, _, config in scheduled(menu):
        r = clips[name]
        require(
            k == r["start"]
            and config == r["calibration"]
            and r["design_sha256"] == menu[k]["sha256"]
            and r["drawing"] == elevation(d),
            "record drift",
        )
        require(
            all(
                not r[obs] if r[flags] else len(r[obs]) == len(r["poses"])
                for obs, flags in (("decoded", "flags"), ("estimate", "estimate_flags"))
            ),
            "lost marker samples",
        )
        for channel in ("decoded", "estimate"):
            requests[(name, channel)] = {"first": k, "drawing": elevation(d), "x": r[channel]}
    require({name for name, _ in requests} == clips.keys(), "unpaired assignment")
    return requests


def ordered(menu, clips):
    requests = inputs(menu, clips)
    return sorted(requests.items(), key=lambda t: digest(t[1]))


def propose(menu, clips):
    batch = ordered(menu, clips)
    shapes = sections(field=True)
    answers = isolate(menu, shapes, [q for _, q in batch])
    result = {k: {} for k in ("decoded", "estimate")}
    for ((name, channel), ticket), action in zip(batch, answers, strict=True):
        require(
            all(not key or (menu[key]["approved"] and key != ticket["first"]) for key in action.values()),
            "unqualified repair",
        )
        result[channel][name] = action
    return {
        "pool": digest(menu),
        "code": version(),
        "sections": digest(shapes),
        "inputs": digest(batch),
        "proposals": result["decoded"],
        "estimated": result["estimate"],
    }


def grade(menu, clips):
    path = HERE / "field-picks.json"
    raw = subprocess.check_output(["git", "show", "HEAD:study/motion/field-picks.json"], cwd=ROOT)
    require(raw == path.read_bytes(), "no committed decisions")
    picks = read(path)
    require(
        version() == picks["code"]
        and digest(ordered(menu, clips)) == picks["inputs"]
        and digest(sections(field=True)) == picks["sections"]
        and digest(menu) == picks["pool"],
        "evidence lock changed",
    )
    trial = solver(menu)
    result = {"picks": digest(picks), "primary": {}, "fine": {}}
    for name, first, d, c, p, _ in scheduled(menu):
        frame = first.split("-")[0]
        for label, dt in [("primary", 0.001), ("fine", 0.0005)]:
            if label == "fine" and name.split("/")[2] != str(SEEDS[0]):
                continue
            row = {}
            for token, v in sorted(menu.items()):
                if not token.startswith(frame + "-") or (
                    token != first and not (token.startswith(frame + "-large-") and v["approved"])
                ):
                    continue
                score, poses = trial(token, d, c, p, dt)
                row[token] = score["reason"]
                if token == first and label == "primary":
                    require(
                        row[token] == clips[name]["first_result"] and poses == clips[name]["poses"],
                        "initial trial changed",
                    )
            result[label][name] = row
        if len(result["primary"]) % 36 == 0:
            print("GRADED", len(result["primary"]), flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("first", "grade", "repeat"))
    parser.add_argument("--out", type=Path, default=ROOT / "out/field-test")
    args = parser.parse_args()
    menu = catalogue()
    if args.stage == "first":
        clips = camera(menu, args.out / "movies")
        emit("field-camera", clips)
        save(args.out / "camera.json", clips)
    else:
        clips = read(HERE / "field-camera.json")
    if args.stage == "grade":
        results = grade(menu, clips)
        emit("field-grade", results)
        save(args.out / "grade.json", results)
    else:
        picks = propose(menu, clips)
        if args.stage == "repeat":
            require(read(HERE / "field-picks.json") == picks, "changed video decisions")
        emit("field-picks", picks)
        save(args.out / "picks.json", picks)
