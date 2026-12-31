"""New assignments after the axle-height finding. Keep camera selection and scoring separate."""

from __future__ import annotations

import argparse
import hashlib
import math
import subprocess
from pathlib import Path

from checks.motion import mount_test
from checks.motion.beam_test import BOUNDS, belongs, packed
from checks.motion.brake import shuffled
from checks.motion.height import held
from checks.motion.mount_test import make_item, read_event, trial
from checks.motion.records import emit
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.bare_frame import INITIAL
from forge.repair.chassis import HERE
from forge.repair.mount import FRAMES, choices
from forge.repair.mount_parts import inventory_check
from forge.repair.rise import action

ANGLES = (170, 209, 237, 253, 305, 345)
ARMS = ("repeat", "direct", "timing", "wheels", "timeout", "measure")
FIRST = HERE / "rise-first.json"
RETRY = HERE / "rise-retry.json"


def plan():
    data = {}
    for angle in ANGLES:
        rows = shuffled(6, "wheel-rise-v1/" + str(angle), [x for b in BOUNDS for x in (b, b)] + [(-2, 2)])
        for i, val in enumerate(rows):
            for name in FRAMES:
                item = make_item(angle, name, i, val[:-1])
                item["ruler_mm"] = math.floor(item["height_mm"] + val[-1] + 0.5)
                data[f"{angle}/{i:02d}/{name}"] = item
    return data


def freeze():
    return {
        "prior": mount_test.freeze(),
        "settings": digest(plan()),
        "physical_trials": 0,
        "physical_success": None,
        "sources": {
            p: sha(ROOT / p)
            for p in (
                "checks/motion/rise_test.py",
                "checks/motion/height.py",
                "forge/repair/rise.py",
                "study/motion/RISE_PLAN.md",
            )
        },
    }


def policy(name, patches, read_ruler):
    event = read_event(patches)
    possible = choices(name, event)
    pick = action(event, read_ruler)
    return {
        "receipt": pick,
        "actions": {
            **{a: possible[a] for a in ARMS[:4]},
            "timeout": possible["conditional"],
            "measure": pick["action"],
        },
    }


def batches(stage):
    return ANGLES if stage == "first" else tuple(10 * a + j for a in ANGLES for j in (0, 1))


def run(stage, job, home):
    require(job in batches(stage), "wrong batch")
    data = {"lock": freeze(), "programs": inventory_check(home / "catalogue"), "runs": {}}
    if stage == "retry":
        require(
            subprocess.check_output(["git", "show", "HEAD:study/motion/rise-first.json"], cwd=ROOT)
            == FIRST.read_bytes(),
            "missing initial deposit",
        )
        origin = read(FIRST)
        require(
            origin["lock"] == data["lock"] and origin["programs"] == data["programs"], "changed trial inputs"
        )
        data["first_sha256"] = sha(FIRST)
    samples = {}
    for key, item in plan().items():
        if not belongs(stage, job, item):
            continue
        if stage == "first":
            acts = {"start": INITIAL}
        else:
            first = origin["runs"][key]
            if held(first, "tight"):
                continue
            suggestion = policy(item["frame"], first["patches"], lambda item=item: item["ruler_mm"])
            require(all(first[k] == v for k, v in suggestion.items()), "changed decisions")
            acts = first["actions"]
        group = {}
        cache = {}
        for arm, command in acts.items():
            if command not in cache:
                row, pose = trial(home / key / arm, item, stage, command)
                if pose is not None:
                    h = hashlib.sha256(pose).hexdigest()
                    samples[h] = packed(pose)
                    row["poses"] = h
                row["tight_hold"] = held(row, "tight")
                cache[command] = row
            group[arm] = cache[command]
        if stage == "first":
            group = group["start"]
            # Deposit the rule even for successes. It never receives a result.
            group.update(policy(item["frame"], group["patches"], lambda item=item: item["ruler_mm"]))
        data["runs"][key] = group
        print("MEASURE", stage, key, len(samples), flush=True)
    save(home / "batch.json", data)
    save(home / "samples.json", samples)
    emit("rise-" + stage, data)
    emit("height-" + stage, samples)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("first", "retry"))
    p.add_argument("--job", required=True, type=int)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    run(args.stage, args.job, args.out or ROOT / "out" / ("rise-" + args.stage) / str(args.job))
