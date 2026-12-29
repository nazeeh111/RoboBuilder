"""Counterfactual scoring. Run only after the corresponding decisions exist in Git."""

from __future__ import annotations

import argparse
import copy
import subprocess
from pathlib import Path

from checks.motion.edits import label
from checks.motion.first import SEEDS, check, schedule, settings
from checks.motion.records import emit
from checks.motion.rig import run
from checks.short_deck import cells
from forge.io import ROOT, STUDY, digest, read, require, save
from forge.repair.chassis import FRAMES, HERE
from forge.repair.editor import EDITORS
from forge.repair.isolated import version
from forge.repair.menu import catalogue
from forge.repair.surfaces import Drawing
from forge.repair.ticks import compile_program


def committed(group):
    """Repository receipts are checked before any alternate trajectory is generated."""
    path = HERE / (group + "-picks.json")
    old = subprocess.check_output(["git", "show", "HEAD:" + str(path.relative_to(ROOT))], cwd=ROOT)
    require(path.read_bytes() == old, "missing committed choices")
    r = read(path)
    require(version() == r["code"], "changed decisions after freeze")
    return r


def regular():
    picks = committed("new")
    menu = catalogue("new")
    original = read(HERE / "first.json")
    check(original, menu)
    require(original.keys() == picks["proposals"].keys() and picks["pool"] == digest(menu), "different tasks")
    result = {"primary": {}, "fine": {}, "picks": digest(picks)}
    for name, draw, c, place, _ in settings():
        for mode, dt in (("primary", 0.001), ("fine", 0.0005)):
            if mode == "fine" and name.split("/")[-1] != str(SEEDS[0]):
                continue
            table = {}
            for program, item in sorted(menu.items()):
                judge, poses = run(item, draw, c, dt, placement=place)
                table[program] = judge["reason"]
                first = original[name + "/" + item["chassis"]]
                if mode == "primary" and first["start"] == program:
                    require(
                        first["first_result"] == table[program] and first["poses"] == poses,
                        "fresh replay of the first attempt disagrees",
                    )
            result[mode][name] = table
        if len(result["primary"]) % 12 == 0:
            print("SCORED", len(result["primary"]), flush=True)
    return result


def unlisted(group):
    picks = committed(group)
    menu = catalogue(group)
    proofs = {}
    for frame in ("ridge",) if group == "ridge" else FRAMES:
        file = read(HERE / (frame + "-edits.json"))
        proofs.update(file["verdicts"])
    if group == "ridge":
        clips = read(HERE / "deck.json")
        old = read(STUDY / "agreement/oracle.json")
        previous = cells()[0]
        env = {k: (Drawing("ramp", 352 + 1000 * c[2]), c[0], {"legacy": (k, c)}) for k, c in previous.items()}
    else:
        clips = read(HERE / "first.json")
        env = {k: (d, c, {"placement": place}) for k, _, d, c, place in schedule(menu)}
    result = {"picks": digest(picks), "primary": {}, "fine": {}, "gate": digest(proofs)}
    for name, choices in sorted(picks["proposals"].items()):
        first = clips[name]["start"]
        if group == "ridge":
            if old[name][first]["passed"]:
                continue
            subset = int(name.split("/")[1]) == SEEDS[0]
        else:
            if clips[name]["first_result"] == "pass":
                continue
            subset = int(name.split("/")[2]) == SEEDS[0]
        draw, condition, extra = env[name]
        for mode in EDITORS:
            ms = choices[mode]
            if ms is None:
                continue
            key = label(first, ms)
            if not proofs[key]["passed"]:
                continue
            sample = result["primary"].setdefault(name, {})
            if key in sample:
                continue
            item = copy.deepcopy(menu[first])
            item["program"], _ = compile_program(item["program"], ms)
            step = 0.0005 if group == "ridge" else 0.001
            score, poses = run(item, draw, condition, step, **extra)
            if name in ("deck02/283", "deck07/283"):
                score["poses"] = poses
            sample[key] = score
            if subset or name in ("deck02/283", "deck07/283"):
                # Use the published 0.25 ms spot-check implementation on the older deck.
                if group == "ridge":
                    from checks.spatial import trial

                    why = trial(item, name, previous[name], 0.00025)["reason"]
                else:
                    why = run(item, draw, condition, 0.0005, **extra)[0]["reason"]
                result["fine"].setdefault(name, {})[key] = why
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", choices=("regular", "ridge", "new"))
    parser.add_argument("--out", type=Path, default=ROOT / "out/motion-grade")
    args = parser.parse_args()
    r = regular() if args.table == "regular" else unlisted(args.table)
    save(args.out / (args.table + ".json"), r)
    emit("grade-" + args.table, r)
