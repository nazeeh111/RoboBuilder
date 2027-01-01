"""Out-of-budget reference with BAM's public parameters. These fits can have seen the target logs."""

from __future__ import annotations

import argparse
import subprocess
from collections import defaultdict
from pathlib import Path

import numpy as np

from checks.joint.archives import TIME, load
from checks.joint.forecast import allocation
from forge.io import require, save

PIN = "1a5cd29e45f775d193af74af607fa363a11a8e5d"


def predict(commands, name, rank, sub=5):
    from bam.model import load_model
    from bam.simulate import Simulator

    # Use an equivalent point mass so the first and second gravitational
    # and inertial moments are preserved, including the end block's inertia.
    masses = []
    lengths = []
    for _, _, z, rig, _, _ in commands:
        weight = rig.G / 9.81
        lengths.append(rig.I / weight if weight else 0.0)
        masses.append(weight * weight / rig.I if rig.I else 0.0)
    high = np.linspace(0.0, 6.0, 600 * sub + 1)
    u = np.stack([np.interp(high, TIME, j[2].command) for j in commands]).T
    start = np.array([j[2].position[0] for j in commands])
    kp, kd = np.array([j[4] for j in commands]).T
    config = {
        "dt": 0.01 / sub,
        "mass": np.array(masses),
        "length": np.array(lengths),
        "arm_mass": 0.0,
        "mass_inertia": 0.0,
        "kp": kp,
        "kd": kd,
        "vin": 24.0 if name == "J288" else 12.0,
        "entries": [{"goal_position": row, "torque_enable": True} for row in u],
    }
    config["entries"][0].update(position=start, speed=np.zeros_like(start))
    model = {"ST3025": "waveshare_st3025", "J288": "unitree_j288"}.get(name, "mangdang_md300_id_" + name[-1])
    y = Simulator(load_model(motor_name=model, model=rank)).rollout_log(config, simulate_control=True)[0]
    y = np.asarray(y)[::sub].T
    require(y.shape == (len(start), 601) and np.isfinite(y).all(), "invalid reference rollout")
    return y


def run(folder, stage, out):
    import bam

    src = Path(bam.__file__).resolve().parents[1]
    require(
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=src, text=True).strip() == PIN
        and not subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=src),
        "use the pinned, unchanged BAM reference",
    )
    plan, _ = allocation(folder, stage)
    inputs = defaultdict(list)
    for mode, name, profile, _, z, target, gains, ids, _ in plan:
        for gain, keys in zip(gains, ids, strict=True):
            inputs[name.split("-")[0]].append((mode, name, z, target, gain, keys))
    results = {
        "scope": "BAM bundled parameters. Public calibration overlap possible. Not a blind controller.",
        "revision": PIN,
        "step_s": 0.002,
        "stage": stage,
        "results": {},
    }
    for rank in ("m1", "m6"):
        # All future measurements are absent from these logs, even at the starting frame.
        forecasts = {key: predict(batch, key, rank) for key, batch in inputs.items()}
        meta, data = load(folder, stage)
        groups = defaultdict(lambda: defaultdict(list))
        records = []
        for device, batch in inputs.items():
            for i, (mode, rig, z, target, gain, ids) in enumerate(batch):
                for k in ids:
                    if meta[k]["status"] != "complete":
                        continue
                    y = forecasts[device][i]
                    err = np.rad2deg(np.mean(abs(data[k][1] - y)))
                    groups[mode][rig].append(err)
                    records.append([k, mode, round(float(err), 6)])
        result = {
            mode: round(float(np.mean([np.mean(s) for s in rigs.values()])), 6)
            for mode, rigs in groups.items()
        }
        print(stage, rank, len(records), result, flush=True)
        results["results"][rank] = {"mae_deg": result, "records": records}
    save(out, results)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("dev", "transfer", "last"))
    p.add_argument("--folder", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    require(not a.out.exists(), "choose a new file")
    run(a.folder, a.stage, a.out)
