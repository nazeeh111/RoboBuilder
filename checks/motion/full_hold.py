"""Independent five-second hold stress test on the full, unchanged upstream Ramp 1 model."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from checks.containment import RATE, STEPS, accepted, measure, rig
from checks.motion.records import emit
from forge.io import ROOT, read, require, save, sha
from forge.repair.chassis import HERE
from forge.repair.kit import construct, lookup

BASE = "pair-96-8x24-d2"
TOKENS = (
    BASE,
    BASE + "@3350",
    BASE + "@3500",
    BASE + "@3850",
    "pair-112-8x24-d3",
    "L80-large-4",
    "F104-0",
    "SF104-small-4",
)
CONDITIONS = ("nominal", "offset", "late", "slow_offset", "fast_offset")


def follow(task):
    from robobuilder.core import obstacles

    token, setting, path, identity = task
    sim = rig(path, identity, STEPS[setting])
    result = sim.run(t_max=10.0, stop_on_result=False, fps=RATE)
    require(
        not result["diverged"]
        and result["t_end"] >= 9.999
        and obstacles.F_RAMP_PLATEAU_L == 0.352
        and obstacles.F_HALF == 0.152,
        "incomplete full simulation or changed ramp",
    )
    d = read(path)
    wheels = sorted(p["name"] for p in d["parts"] if "wheel" in p["name"])
    motors = sorted(p["name"] for p in d["parts"] if "motor" in p["name"])
    require(len(wheels) == 4 and len(motors) == 2, "unexpected topology")
    positions = np.array([[frame["parts"][name][0] for name in wheels] for frame in sim.record])
    times = np.array([frame["t"] for frame in sim.record])
    brakes = {e.split(":")[0]: float(t) for t, e in result["events"] if e in (n + ": brake" for n in motors)}
    mapped = {"motor_f" if "front" in k else "motor_r" if "rear" in k else k: v for k, v in brakes.items()}
    start = sim.ob.params["plateau_x_m"]
    height = sim.ob.params["rise_m"]
    goal = result.get("reached_goal_s")
    interval = measure(positions, times, goal, start, height, mapped)
    if interval and token.startswith("SF"):
        # The earlier 25–37 mm rest-height check was specific to the 31.32 mm wheel radius.
        # Shift its rest interval by the difference in tyre radii. Preserve raw heights.
        last = interval["last_min_height_mm"] + 9.72
        high = interval["last_max_height_mm"] + 9.72
        interval["radius_adjusted_rest"] = 25 <= last and high <= 37
    row = {
        "token": token,
        "setting": setting,
        "design_sha256": identity,
        "crossed": bool(result.get("crossed") or result.get("passed")),
        "failure": result.get("failure"),
        "brake_s": brakes,
        "goal_s": goal,
        "window": interval,
    }
    row["held"] = passed(row)
    return row


def passed(row):
    w = row["window"]
    if row["token"].startswith("SF") and w:
        adjusted = {
            **w,
            "last_min_height_mm": w["last_min_height_mm"] + 9.72,
            "last_max_height_mm": w["last_max_height_mm"] + 9.72,
        }
        return accepted({**row, "window": adjusted})
    return accepted(row)


def checks(table, files):
    require(set(table) == set(TOKENS), "missing audited programs")
    for token, path in files.items():
        rows = table[token]
        require(rows.keys() == set(CONDITIONS), "different conditions")
        for label, v in rows.items():
            require(
                v["token"] == token
                and v["design_sha256"] == sha(path)
                and v["setting"] == label
                and v["held"] == passed(v),
                "invalid member",
            )
            w = v["window"]
            if w is not None:
                require(w["samples"] == 501 and len(w["edge_10hz_mm"]) == 51, "incomplete margin history")
        print(
            "MEASURE",
            token,
            sum(t["crossed"] for t in rows.values()),
            sum(t["held"] for t in rows.values()),
            flush=True,
        )


def run(folder, simulate=False):
    files = {k: construct(k, folder / k)[1] for k in TOKENS}
    for k, p in files.items():
        lookup(k, p)
    if simulate:
        results = {k: {} for k in files}
        tasks = [(k, scene, path, sha(path)) for k, path in files.items() for scene in CONDITIONS]
        with ProcessPoolExecutor(max_workers=2) as pool:
            for r in pool.map(follow, tasks):
                results[r["token"]][r["setting"]] = r
                print("FOLLOW", r["token"], r["setting"], r["crossed"], r["held"], flush=True)
    else:
        results = read(HERE / "full-hold.json")
    checks(results, files)
    save(folder / "full-hold.json", results)
    if simulate:
        emit("full-hold", results)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--simulate", action="store_true")
    p.add_argument("--out", type=Path, default=ROOT / "out/full-hold")
    args = p.parse_args()
    run(args.out, args.simulate)
