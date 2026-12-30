"""Challenge the need for any drawing checks or live observation. No access to prior retry outcomes."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from checks.motion.brake import shuffled
from checks.motion.records import emit
from checks.motion.slope_gate import GATE, INITIAL, SLOPES, TIMES
from checks.motion.slope_test import FIRST as PRIOR
from checks.motion.slope_test import library, lock, plan, trial
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.repair.chassis import HERE
from forge.repair.landmark import decide
from forge.repair.slope import adjacent, release

FIRST = HERE / "clock-first.json"
RETRO = HERE / "clock-retro-options.json"
GRADES = {"clock-retro": HERE / "clock-retro.json", "clock-retry": HERE / "clock-retry.json"}
LIMITS = [(0.85, 1.20), (0.0, 0.20), (-0.003, 0.003), (-2.0, 2.0), (-0.025, 0.025)]
LIVE = ("all", "stock_crossed", "actual_crossed", "actual_held")
ARMS = ("unchanged", "direct", "centre", "first", *LIVE)
ADDED = ("all", "centre", "first")


def settings(retro=False):
    items = plan()
    if not retro:
        values = {
            s: shuffled(8, "clock-stress-v1/" + str(s), [v for v in LIMITS for _ in range(2)]) for s in SLOPES
        }
        for row in items.values():
            draw = values[row["s"]][row["index"]]
            row.update(first=list(draw[::2]), retry=list(draw[1::2]))
    return items


def freeze(retro):
    return {
        "original": lock(),
        "clock": sha(Path(__file__)),
        "plan": sha(HERE / "CLOCK_PLAN.md"),
        "settings": digest(settings(retro)),
        "retrospective": retro,
        "physical_trials": 0,
        "physical_pass": None,
    }


def choose(item, x, bank):
    e = decide(item["span_mm"], item["crest_mm"], x)
    held = bank["actual_held"]
    require(held, "no fixed reference option")
    centre = min(held, key=lambda t: (abs(2 * t - min(held) - max(held)), t))
    return {
        "unchanged": INITIAL,
        "direct": adjacent(e),
        "centre": centre,
        "first": release(e, held),
        "all": list(TIMES),
        **{n: bank[n] for n in LIVE if n != "all"},
    }


def retrospective():
    g = read(GATE)
    old = read(PRIOR)
    require(old["lock"] == lock() and not old["excluded"], "prior study changed")
    data = {"lock": freeze(True), "source": sha(PRIOR), "runs": {}}
    for key, i in plan().items():
        row = old["runs"][key]
        if not row["held"]:
            choices = choose(i, row["x"], library(g, i["frame"], i["s"]))
            data["runs"][key] = {k: choices[k] for k in ADDED}
    return data


def jobs(stage):
    return tuple(10 * s + j for s in SLOPES for j in (0, 1)) if stage == "clock-retry" else SLOPES


def within(stage, job, i):
    return job == i["s"] * 10 + i["index"] // 4 if stage == "clock-retry" else job == i["s"]


def committed(path):
    require(
        subprocess.check_output(["git", "show", "HEAD:" + str(path.relative_to(ROOT))], cwd=ROOT)
        == path.read_bytes(),
        "deposit the initial record before attempts",
    )
    return read(path)


def run(stage, job, home):
    retro = stage == "clock-retro"
    require(job in jobs(stage), "unknown batch")
    g = read(GATE)
    data = {"lock": freeze(retro), "runs": {}}
    if stage != "clock-first":
        src = RETRO if retro else FIRST
        picks = committed(src)
        require(picks["lock"] == data["lock"], "changed policy")
        if retro:
            require(picks == retrospective(), "changed retrospective options")
        data["first_sha256"] = sha(src)
    for k, i in settings(retro).items():
        if not within(stage, job, i):
            continue
        options = library(g, i["frame"], i["s"])
        if stage == "clock-first":
            result = trial(home / k, i, "first", INITIAL)
            result["actions"] = choose(i, result["x"], options)
        else:
            if retro:
                if k not in picks["runs"]:
                    continue
                actions = picks["runs"][k]
            else:
                first = picks["runs"][k]
                if first["held"]:
                    continue
                actions = choose(i, first["x"], options)
                require(actions == first["actions"], "unregistered alternative")
            result = {}
            cache = {}
            for arm, action in actions.items():
                token = digest(action)
                if arm == "first" and action is None:
                    result[arm] = {"held": False, "omitted": "no timely first-film slot"}
                    continue
                if token not in cache:
                    cache[token] = trial(home / k / arm, i, "retry", action)
                result[arm] = cache[token]
        data["runs"][k] = result
        print("MEASURE", stage, k, flush=True)
    save(home / "values.json", data)
    emit(stage, data)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["clock-first", *GRADES, "reserve"])
    p.add_argument("--job", type=int)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.stage == "reserve":
        options = retrospective()
        require(not RETRO.exists() or read(RETRO) == options, "changed choices")
        if not RETRO.exists():
            with RETRO.open("xb") as f:
                f.write(encode(options) + b"\n")
        print("Deposited retrospective schedules", len(options["runs"]), sha(RETRO))
    else:
        run(args.stage, args.job, args.out or ROOT / "out" / args.stage / str(args.job))
