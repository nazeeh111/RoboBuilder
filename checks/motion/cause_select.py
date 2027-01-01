"""Bind the unilateral launch measurement and select a stress test without evaluating another build."""

from __future__ import annotations

import argparse
import math
import tempfile
from pathlib import Path
from types import SimpleNamespace

from checks.motion.beam_record import deposit
from checks.motion.cause_observe import MEASURE, verify
from checks.motion.cause_probe import (
    BENCHES,
    BODIES,
    CHECKS,
    GRID,
    HERE,
    PROBE,
    SEPARATE,
    SETTINGS,
    assumption,
    design,
    lock,
    source,
)
from forge.cause import nominate
from forge.evidence import records
from forge.io import STUDY, digest, encode, read, require, sha
from forge.trials import joined

DATA = HERE / "rope-grid.json"
FITS = "original/original"
# The learned JSON omits these defaults. They come from the pinned simulator Params.
DEFAULTS = SimpleNamespace(
    m_stall_nm=0.075,
    m_no_load_rad_s=41.9,
    l_stall_nm=0.13,
    axle_fric_nm=0.0005,
    servo_torque_nm=0.10,
    servo_w0_rad_s=13.09,
    cord_tension_n=25.0,
)


def held_out():
    registry = read(STUDY / "trials/index.json")
    cohort = joined(registry)[0]
    designs = records()
    result = {}
    for name, v in sorted(cohort.items()):
        d = designs[name]
        if (
            v["split"] != "reserved"
            or v["early_overlap"]
            or v["match"] != "byte"
            or v["first"] not in ("pass", "fail")
            or d["specs"]
        ):
            continue
        require(registry["designs"][v["path"]]["design_sha256"] == d["design_sha256"], "design not identical")
        result[name] = {"bench": d["bench"], "level": d["level"], "sha256": d["design_sha256"]}
    require(
        len(result) == 23 and {v["bench"] for v in result.values()} == set(BENCHES),
        "wrong independent inputs",
    )
    return result


def physical():
    # Never ask a redesign outcome to stand in for a new command on the original.
    registry = read(STUDY / "trials/index.json")
    parent = sha(source("original"))
    design_id = "runs/sonnet-5.5/cross/rope_L1/accepted/design.json"
    require(registry["designs"][design_id]["design_sha256"] == parent, "wrong original mechanism")
    trials = [r for r in registry["trials"] if r.get("path") == design_id]
    require(
        len(trials) == 3
        and {r["recorded_try"] for r in trials} == {0, 1, 2}
        and all(r["identity"] and r["label"] == "fail" for r in trials)
        and len({r["clip"] for r in trials}) == 3,
        "a different first observation",
    )
    reading = verify(read(MEASURE))
    return {"failed": True, "small_motion": reading["small_motion"]}


def validate(row, signature, key, setting):
    base = read(SETTINGS)["params"]
    params = assumption(base, DEFAULTS, key, setting == "late")
    diff = {k: v for k, v in params.items() if k not in base or v != base[k]}
    require(
        row["parameters"] == diff
        and row["design"] == signature
        and row["model"] == key
        and row["setting"] == setting
        and row["engine"] == "3.12.0",
        "different probe",
    )
    require(
        type(row["diverged"]) is bool
        and (row["crossed"] is None if row["diverged"] else type(row["crossed"]) is bool),
        "missing solver status",
    )
    require(row["end_s"] >= 0 or row["diverged"], "wrong simulation clock")
    if row["crossed"]:
        require(row["time_s"] is not None and row["time_s"] >= 0 and not row["failure"], "invalid crossing")


def travel(row):
    xs = row["samples"]
    require(
        type(xs) is list
        and len(xs) <= 84
        and all(len(p) == 3 and all(math.isfinite(x) for x in p) for p in xs),
        "invalid drum samples",
    )
    if row["diverged"] or not xs:
        return None
    require(
        0 <= xs[0][0] < 0.09 and all(abs(t - xs[0][0] - i / 12) < 0.0011 for i, (t, _, _) in enumerate(xs)),
        "wrong drum sample clock",
    )
    _, rear, front = xs[0]
    span = front - rear
    require(90 < span < 98, "unexpected drum spacing")
    return [abs((f + r) - (front + rear)) / (2 * span) for t, r, f in xs]


def first_data(grid):
    signature = sha(source("original"))
    require(grid.keys() == GRID.keys(), "missing model")
    output = {}
    locked = lock()
    for k in GRID:
        panel = grid[k]
        require(panel["model"] == k and panel["lock"] == locked, "different calibration")
        rows = panel["runs"][FITS]
        require(rows.keys() == set(CHECKS), "missing condition")
        result = output[k] = {}
        for t, v in rows.items():
            validate(v, signature, k, t)
            xs = travel(v)
            result[t] = {
                "crossed": v["crossed"],
                "valid": bool(xs and len(xs) == 84),
                "travel": max(xs) if xs else None,
            }
    return output


def receipt(grid, selection):
    observed = physical()
    inputs = first_data(grid)
    result = nominate(observed, inputs)
    return {
        **result,
        "selection_sha256": digest(selection),
        "observation": observed,
        "proof_sha256": digest(inputs),
        "measurement_sha256": sha(MEASURE),
        "original_sha256": sha(source("original")),
        "scope": "Dry falsification only. Prior hardware labels are public. The source simulator is unchanged.",
    }


def inspect_grid(grid):
    details = {}
    with tempfile.TemporaryDirectory() as tmp:
        for b in BODIES:
            for p in BODIES:
                path = design(b, p, Path(tmp))
                signatures = sha(path)
                require(
                    {k: v for k, v in read(path).items() if k != "motor_program"}
                    == {k: v for k, v in read(source(b)).items() if k != "motor_program"}
                    and read(path)["motor_program"] == read(source(p))["motor_program"],
                    "mixed body and control",
                )
                key = b + "/" + p
                for name, package in grid.items():
                    require(
                        len(package["runs"]) == 4 and package["runs"][key].keys() == set(CHECKS),
                        "missing interventions",
                    )
                    for setting, r in package["runs"][key].items():
                        validate(r, signatures, name, setting)
                        travel(r)
                details[key] = signatures
    require(len(set(details.values())) == 4, "duplicate combination")
    return details


def merge(folder):
    grid = {k: read(folder / ("cause-" + k + ".json")) for k in GRID}
    cases = held_out()
    choice = receipt(grid, cases)
    inspect_grid(grid)
    for p, value in ((DATA, grid), (SEPARATE, cases), (PROBE, choice)):
        deposit(p, encode(value) + b"\n")
    return choice


def check():
    data, cases = read(DATA), read(SEPARATE)
    require(cases == held_out(), "unexpected hardware selection")
    choice = receipt(data, cases)
    require(choice == read(PROBE), "nomination changed")
    inspect_grid(data)
    return choice


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--merge", type=Path)
    args = parser.parse_args()
    print(merge(args.merge) if args.merge else check())
