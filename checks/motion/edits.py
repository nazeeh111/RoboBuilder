"""Submit each distinct proposed time edit exactly once on the original Ramp 1.

Every method is charged for its own proposal. Eligibility is independent of
any counterfactual result. The source and destination hardware must match.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from checks.motion.records import emit
from forge.design import inspect
from forge.io import ROOT, STUDY, digest, read, require, save, sha
from forge.judge import check_binding, official
from forge.repair.chassis import FRAMES, HERE
from forge.repair.editor import EDITORS
from forge.repair.menu import design
from forge.repair.ticks import compile_program


def materialize(key, ms, folder):
    require(type(ms) is int and ms > 0 and not ms % 50, "unknown timeline bin")
    _, p = design(key, folder / "start")
    data = read(p)
    data["motor_program"], _ = compile_program(data["motor_program"], ms)
    result = save(folder / "design.json", data)
    report = inspect(result, read(ROOT / "examples/task.json"))
    require(report["ok"] and not report["warnings"], f"invalid trial program {key} at {ms}")
    return result


def selected(group):
    first = read(HERE / ("deck.json" if group == "ridge" else "first.json"))
    choices = read(HERE / f"{group}-picks.json")["proposals"]
    require(first.keys() == choices.keys(), "unmatched proposal")
    if group == "ridge":
        # This is downstream of the signed proposals. Only the first outcome
        # determines if a proposal will be used.
        source = read(STUDY / "agreement/oracle.json")
        failed = {k for k, s in first.items() if not source[k][s["start"]]["passed"]}
    else:
        failed = {k for k, s in first.items() if s["first_result"] != "pass"}
    return sorted(
        {
            (first[k]["start"], choices[k][arm])
            for k in failed
            for arm in EDITORS
            if choices[k][arm] is not None
        }
    )


def label(key, ms):
    return key + "@" + str(ms)


def jobs(which):
    group = "ridge" if which == "ridge" else "new"
    cases = selected(group)
    if which == "ridge":
        # Evaluate the requested examples first for convenient log inspection.
        return sorted(cases, key=lambda p: (p[0] != "pair-96-8x24-d2" or p[1] not in (3500, 3850, 3350), p))
    return [q for q in cases if q[0].split("-")[0] == which]


def verify(which, folder, simulate=False):
    table = {} if simulate else read(HERE / f"{which}-edits.json")["verdicts"]
    output = {}
    for i, (key, ms) in enumerate(jobs(which)):
        token = label(key, ms)
        path = materialize(key, ms, folder / token)
        v = official(path, "ramp", 1) if simulate else table[token]
        check_binding(v, path, "ramp", 1)
        require(v["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"), "stale reference")
        require(
            v["validate"]["ok"]
            and not v["review_critical"]
            and len(v["nudges"]) == 2
            and not any(t.get("error") for t in (v["plain"], *v["nudges"])),
            "incomplete test",
        )
        output[token] = v
        print("EDIT", i, token, v["passed"], v["plain"]["time_s"], flush=True)
        if simulate:
            save(folder / "edits.json", output)
    if simulate:
        emit(which, output)
    else:
        require(output == table, "unexpected additional time bins")
    print(
        "EDIT_GATE", which, digest(output), len(output), sum(v["passed"] for v in output.values()), flush=True
    )
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=("ridge", *FRAMES))
    parser.add_argument("--simulate", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "out/time-gate")
    opt = parser.parse_args()
    verify(opt.group, opt.out / opt.group, opt.simulate)
