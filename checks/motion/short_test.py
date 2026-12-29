"""Fresh transfer study for the compact drives. Separate first videos, anonymous choices and scoring."""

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

from checks.motion.contact import check_inertia, refined
from checks.motion.first import SEEDS
from checks.motion.records import emit
from checks.motion.render import capture
from checks.motion.rig import run
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.physics import Conditions
from forge.repair.board import SHAPES, elevation, parse
from forge.repair.chassis import HERE
from forge.repair.compact import FRAMES, catalogue, draft
from forge.repair.section import sections
from forge.repair.solids import dimensions

SOURCES = (
    "io.py",
    *(f"repair/{k}.py" for k in ("board", "board_worker", "salvage", "policy", "geometry", "video")),
)


def version():
    return digest({k: sha(ROOT / "forge" / k) for k in SOURCES})


def settings(certified=False):
    for surface, limits in SHAPES.items():
        rng = Random(("compact-certified-v1/" if certified else "compact-v1/") + surface)
        cols = []
        for a, b in (limits, (0.60, 1.04), (0.74, 1.16), (0, 0.11), (0.018, 0.06), (265, 350)):
            col = [a + (b - a) * (i + rng.random()) / 16 for i in range(16)]
            rng.shuffle(col)
            cols.append(col)
        for i, (h, grip, power, delay, drag, length) in enumerate(zip(*cols, strict=True)):
            draw = parse({"surface": surface, "dimension": h, "landing_mm": length})
            for j, seed in enumerate(SEEDS):
                key = f"{surface}/{i:02d}/{seed}"
                start = Random(("compact-certified-placement/" if certified else "compact-placement/") + key)
                c = Conditions(
                    grip=grip, power=power, delay=delay, drag=drag, shift=start.uniform(-0.005, 0.005)
                )
                place = (start.uniform(-0.008, 0.008), math.radians(start.uniform(-3, 3)))
                yield f"{surface}/{i + (16 if certified else 0):02d}/{seed}", draw, c, place, i + j


def strict_starts():
    return list(strict_schedule(catalogue()))


def strict_schedule(menu):
    possible = {f: sorted(k for k in menu if k.startswith(f + "-small-")) for f in FRAMES}
    for name, draw, c, place, n in settings():
        for f, options in possible.items():
            if len(options) >= 2:
                yield name + "/" + f, options[n % len(options)], draw, c, place


def schedule(menu):
    require(
        all(v["approved"] == ("-large-" in k) for k, v in menu.items()) and len(menu) == 24,
        "eligibility changed",
    )
    for certified, size in [(False, "small"), (True, "large")]:
        for name, d, c, p, i in settings(certified):
            for frame in FRAMES:
                key = f"{frame}-{size}-{i % 6}"
                yield name + "/" + frame, key, d, c, p


def bodies(menu):
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        for k, item in menu.items():
            if item["chassis"] in result:
                continue
            _, path = draft(k, Path(tmp) / k)
            require(sha(path) == item["sha256"], "unrecognized frame")
            result[item["chassis"]] = dimensions(path)
    return result


def solver(menu):
    shapes = bodies(menu)
    checked = set()

    def simulate(k, draw, c, p, dt):
        current = menu[k]
        frame = current["chassis"]

        def detailed(xml):
            result = refined(xml, shapes[frame])
            if frame not in checked:
                check_inertia(xml, result)
                checked.add(frame)
            return result

        return run(current, draw, c, dt, placement=p, transform=detailed)

    return simulate


def camera(menu, folder):
    require(not folder.exists(), "use a new folder")
    simulate = solver(menu)
    result = {}
    for name, first, d, c, p in schedule(menu):
        outcome, poses = simulate(first, d, c, p, 0.001)
        path = folder / (name + "-SIM.mp4")
        obs = capture(path, d, menu[first]["model"], poses)
        result[name] = {
            "start": first,
            "first_result": outcome["reason"],
            "poses": poses,
            "decoded": list(obs.x),
            "flags": list(obs.flags),
            "video_sha256": sha(path),
            "design_sha256": menu[first]["sha256"],
            **elevation(d),
        }
        if len(result) % 48 == 0:
            print("FILMED", len(result), flush=True)
    require(result, "no eligible initial program")
    return result


def isolate(menu, shapes, tickets):
    data = encode({"tickets": tickets, "menu": menu, "shapes": shapes})
    with tempfile.TemporaryDirectory() as tmp:
        for path in SOURCES:
            dst = Path(tmp) / "forge" / path
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / "forge" / path, dst)
        process = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                "-c",
                "import sys;sys.path.insert(0,'.');from forge.repair.board_worker import main;main()",
            ],
            input=data,
            capture_output=True,
            check=False,
            timeout=3600,
            cwd=tmp,
        )
        require(process.returncode == 0, process.stderr.decode(errors="replace")[-700:])
        return json.loads(process.stdout)


def requests(menu, clips):
    result = {}
    for name, key, d, _, _ in schedule(menu):
        r = clips[name]
        spec = elevation(d)
        require(
            r["start"] == key
            and r["design_sha256"] == menu[key]["sha256"]
            and all(r[t] == v for t, v in spec.items()),
            "first attempt drift",
        )
        require(not r["flags"] or not r["decoded"], "invalid motion flags")
        result[name] = {"first": key, "x": r["decoded"], "drawing": spec}
    require(result.keys() == clips.keys(), "incomplete first records")
    return result


def propose(menu, clips):
    tickets = requests(menu, clips)
    order = sorted(tickets, key=lambda k: digest(tickets[k]))
    shapes = sections(compact=True)
    answers = isolate(menu, shapes, [tickets[k] for k in order])
    return {
        "code": version(),
        "pool": digest(menu),
        "inputs": digest(tickets),
        "sections": digest(shapes),
        "proposals": dict(zip(order, answers, strict=True)),
    }


def grade(menu, clips):
    file = HERE / "compact-picks.json"
    require(
        subprocess.check_output(["git", "show", "HEAD:study/motion/compact-picks.json"], cwd=ROOT)
        == file.read_bytes(),
        "uncommitted choices",
    )
    choices = read(file)
    require(
        choices["code"] == version()
        and choices["pool"] == digest(menu)
        and choices["sections"] == digest(sections(compact=True))
        and choices["inputs"] == digest(requests(menu, clips))
        and choices["proposals"].keys() == clips.keys(),
        "inputs changed since lock",
    )
    simulate = solver(menu)
    result = {"picks": digest(choices), "primary": {}, "fine": {}}
    for name, first, d, c, p in schedule(menu):
        frame = first.split("-")[0]
        for kind, step in (("primary", 0.001), ("fine", 0.0005)):
            if kind == "fine" and int(name.split("/")[2]) != SEEDS[0]:
                continue
            row = {}
            for k in sorted(menu):
                if not k.startswith(frame + "-") or (k != first and not menu[k]["approved"]):
                    continue
                v, poses = simulate(k, d, c, p, step)
                row[k] = v["reason"]
                if kind == "primary" and first == k:
                    require(
                        v["reason"] == clips[name]["first_result"] and poses == clips[name]["poses"],
                        "initial observation drift",
                    )
            result[kind][name] = row
        if len(result["primary"]) % 32 == 0:
            print("SCORED", len(result["primary"]), flush=True)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("first", "grade", "repeat"))
    p.add_argument("--out", type=Path, default=ROOT / "out/compact-test")
    args = p.parse_args()
    require(not strict_starts(), "strict protocol now eligible")
    m = catalogue(sources=True)
    if args.stage == "first":
        clips = camera(m, args.out / "films")
        emit("compact-camera", clips)
        save(args.out / "first.json", clips)
    else:
        clips = read(HERE / "compact-camera.json")
    if args.stage == "grade":
        g = grade(m, clips)
        emit("compact-grade", g)
        save(args.out / "grade.json", g)
    else:
        predictions = propose(m, clips)
        if args.stage == "repeat":
            require(read(HERE / "compact-picks.json") == predictions, "choices changed")
        emit("compact-picks", predictions)
        save(args.out / "picks.json", predictions)
