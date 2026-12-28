"""Independent post-crossing measurement on unmodified MuJoCo part poses."""

from __future__ import annotations

import argparse
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.io import ROOT, STUDY, digest, read, require, save, sha
from forge.package import named_spec

INITIAL = "pair-96-8x24-d4"
WHEELS = ("wheel_fr", "wheel_fl", "wheel_rr", "wheel_rl")
SELECT = {
    "nominal": (1.0, 0.0, 0.0),
    "low": (0.945, 0.03, 0.0),
    "medium": (1.06, 0.075, 0.0),
    "high": (1.11, 0.10, 0.0),
}
VERIFY = {
    "offset": (1.0, 0.0, 0.001),
    "late": (1.0, 0.05, 0.0),
    "slow_offset": (0.97, 0.065, -0.001),
    "fast_offset": (1.085, 0.09, 0.001),
}
STEPS = {**SELECT, **VERIFY}
RATE = 100


def measure(xyz, times, goal, edge, rise, brakes):
    """Units in the ledger are mm. Use every sample in the support test."""
    if goal is None:
        return None
    require(math.isfinite(goal) and goal >= 0, "invalid goal time")
    require(xyz.shape == (len(times), 4, 3) and np.isfinite(xyz).all(), "unresolved wheel positions")
    require(
        len(times) >= 2 and np.allclose(np.diff(times), 1 / RATE, atol=0.0006, rtol=0), "gaps in recorder"
    )
    begin = int(np.searchsorted(times, goal - 1.0e-6))
    finish = begin + 5 * RATE
    if finish >= len(times):
        return None
    window = xyz[begin : finish + 1] * 1000.0
    t = times[begin : finish + 1]
    xx, yy, zz = window[:, :, 0], window[:, :, 1], window[:, :, 2] - rise * 1000.0
    rear = xx - edge * 1000.0
    front = 352.0 - rear
    side = 152.0 - np.abs(yy)
    margin = np.minimum(np.minimum(front, rear), side).min(axis=1)
    limit = RATE + 1
    bad = np.flatnonzero((margin < 0) | (zz.min(axis=1) < 20.0))
    over = np.flatnonzero(front.min(axis=1) < 0)

    def first(indices):
        return round(float(t[indices[0]]), 4) if len(indices) else None

    def number(v):
        return round(float(v), 5)

    return {
        "samples": len(t),
        "start_s": number(t[0]),
        "end_s": number(t[-1]),
        "worst_edge_mm": number(margin.min()),
        "worst_height_mm": number(zz.min()),
        "final_edge_mm": number(margin[-limit:].min()),
        "last_min_height_mm": number(zz[-limit:].min()),
        "last_max_height_mm": number(zz[-limit:].max()),
        "last_range_mm": number(np.ptp(window[-limit:], axis=0).max()),
        "brakes_in_time": set(brakes) == {"motor_f", "motor_r"} and max(brakes.values()) <= goal + 4.0,
        "first_support_violation_s": first(bad),
        "first_front_overrun_s": first(over),
        "last_centres_mm": [[number(x), number(y), number(z)] for x, y, z in window[-1]],
        # Reduced history for visual inspection. All extrema above use 100 Hz.
        "edge_10hz_mm": [round(float(v), 2) for v in margin[::10]],
    }


def accepted(row):
    m = row["window"]
    return bool(
        row["crossed"]
        and m
        and m["samples"] == 501
        and m["worst_edge_mm"] >= 0
        and m["worst_height_mm"] >= 20
        and m["first_support_violation_s"] is None
        and m["last_min_height_mm"] >= 25
        and m["last_max_height_mm"] <= 37
        and m["last_range_mm"] <= 3
        and m["brakes_in_time"]
    )


def rig(path, expected, settings, *, setback=0.0):
    """Same perturbations as robobuilder.sim.run, plus optional approach-only translation."""
    from robobuilder.sim.csim import CrossSim, Params
    from robobuilder.sim.run import load_params

    prm, src = load_params()
    require(
        sha(path) == expected and sha(src) == sha(ROOT / "robobuilder/sim/params/learned.json"),
        "program or parameter drift",
    )
    power, delay, lateral = settings
    if power != 1:
        for k in ("m_stall_nm", "l_stall_nm", "m_no_load_rad_s", "servo_torque_nm", "servo_w0_rad_s"):
            prm[k] = float(prm.get(k, getattr(Params(), k))) * power
    prm["program_late_s"] = float(prm.get("program_late_s", 0.0)) + delay
    sim = CrossSim(str(path), "ramp", 1, prm)
    if lateral or setback:
        sim.world = {k: (pos + np.array([-setback, lateral, 0.0]), q) for k, (pos, q) in sim.world.items()}
        sim._build()
    sim.record = []
    return sim


def simulate_one(args):
    """Continue after official goal credit to measure actual stop margins."""
    from robobuilder.core import obstacles

    key, scene, path, expected, *override = args
    require(len(override) <= 1, "one fixed scenario per run")
    sim = rig(path, expected, override[0] if override else STEPS[scene])
    result = sim.run(t_max=10.0, stop_on_result=False, fps=RATE)
    require(not result["diverged"] and result["t_end"] >= 9.999, "missing full trajectory")
    require(obstacles.F_RAMP_PLATEAU_L == 0.352 and obstacles.F_HALF == 0.152, "unsupported plateau")
    positions = np.array([[row["parts"][name][0] for name in WHEELS] for row in sim.record])
    times = np.array([row["t"] for row in sim.record])
    brakes = {
        e.split(":")[0]: float(t) for t, e in result["events"] if e in ("motor_f: brake", "motor_r: brake")
    }
    start = sim.ob.params["plateau_x_m"]
    height = sim.ob.params["rise_m"]
    goal = result.get("reached_goal_s")
    verification = measure(positions, times, goal, start, height, brakes)
    entry = {
        "program": key,
        "design_sha256": expected,
        "condition": scene,
        "crossed": bool(result.get("crossed") or result.get("passed")),
        "goal_s": goal,
        "failure": result.get("failure"),
        "brake_s": brakes,
        "window": verification,
    }
    entry["contained"] = accepted(entry)
    return entry


def rank(table, bank):
    result = []
    require(set(table) == set(bank["controls"]), "unbalanced control bank")
    for key, items in table.items():
        require(set(items) == SELECT.keys(), "incomplete selection")
        good = [r for r in items.values() if accepted(r)]
        result.append(
            {
                "key": key,
                "qualified": accepted(items["nominal"]) and accepted(items["high"]),
                "stops": len(good),
                "min_final_margin_mm": min((s["window"]["final_edge_mm"] for s in good), default=None),
                "cpp": sum(r[key]["passed"] for r in bank["prior"].values()),
            }
        )
    return sorted(
        result,
        key=lambda r: (
            not r["qualified"],
            -r["stops"],
            -(r["min_final_margin_mm"] if r["min_final_margin_mm"] is not None else -1.0e6),
            -r["cpp"],
            r["key"],
        ),
    )


def validate(data):
    bank = read(STUDY / "decision-bank.json")
    require(data["selection"] == rank(data["screen"], bank), "ranking drift")
    expected = data["selection"][0]
    chosen = expected["key"] if expected["qualified"] else None
    require(chosen == data["selected"], "changed selection")
    require(set(data["verification"]) == {x for x in (chosen, INITIAL) if x}, "wrong holdback")
    for group, scenes in (("screen", SELECT), ("verification", VERIFY)):
        for k, v in data[group].items():
            require(v.keys() == scenes.keys(), "incomplete series")
            for condition, r in v.items():
                require(
                    r["design_sha256"] == bank["controls"][k]
                    and r["condition"] == condition
                    and r["program"] == k
                    and type(r["crossed"]) is bool
                    and r["contained"] == accepted(r),
                    "invalid outcome",
                )
                window = r["window"]
                if window:
                    require(
                        len(window["edge_10hz_mm"]) == 51
                        and abs(window["end_s"] - window["start_s"] - 5.0) < 0.001
                        and abs(window["start_s"] - r["goal_s"]) < 0.011,
                        "incorrect duration",
                    )
                    require(
                        window["worst_edge_mm"] <= min(window["edge_10hz_mm"]) + 0.006, "missed excursion"
                    )
    return chosen


def generate(folder, workers):
    require(not folder.exists(), "choose an unused output path")
    require(
        1 <= workers <= 4
        and not any(
            k in os.environ
            for k in ("RB_SETTLE_S", "CSIM_PARAMS", "RB_START_DY", "RB_SETTLE_DELTA", "RB_SUPPLY_SCALE")
        ),
        "external perturbation or unsupported worker count",
    )
    import mujoco

    require(mujoco.__version__ == "3.12.0", "incorrect physics engine")
    bank = read(STUDY / "decision-bank.json")
    paths = {k: named_spec(k, folder / "programs" / k)[1] for k in bank["controls"]}

    def batch(names, labels):
        data = {k: {} for k in names}
        tasks = [(k, c, paths[k], bank["controls"][k]) for k in names for c in labels]
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for r in pool.map(simulate_one, tasks):
                data[r["program"]][r["condition"]] = r
                print("CONTAINMENT", r["program"], r["condition"], r["crossed"], r["contained"], flush=True)
        return data

    screen = batch(sorted(paths), SELECT)
    choices = rank(screen, bank)
    selected = choices[0]["key"] if choices[0]["qualified"] else None
    report = {"selection": choices, "selected": selected, "screen": screen}
    save(folder / "selection.json", report)
    print("FROZEN_SELECTION", selected, digest(report), flush=True)
    report["verification"] = batch(sorted({k for k in (selected, INITIAL) if k}), VERIFY)
    validate(report)
    save(folder / "report.json", report)
    print("STOP_RECORD", digest(report), flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--simulate", action="store_true")
    cli.add_argument("--out", type=Path, default=ROOT / "out/containment")
    cli.add_argument("--workers", type=int, default=2)
    args = cli.parse_args()
    if args.simulate:
        generate(args.out, args.workers)
    else:
        ledger = read(STUDY / "harness/containment.json")
        print("Qualified program", validate(ledger))
        for k in ledger["selection"]:
            print(k["key"], k["stops"], "of 4", k["min_final_margin_mm"])
