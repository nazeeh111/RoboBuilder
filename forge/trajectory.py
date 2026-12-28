"""Display trajectories from the native projection, using the actual controller timing."""

from __future__ import annotations

from dataclasses import asdict
import math

from .io import ROOT, read, sha
from .physics import Conditions, record, simulate, terrain
from .search import projected

CASES = {
    "Nominal": Conditions(),
    "Lower grip": Conditions(grip=0.64),
    "Reduced motor output": Conditions(power=0.82),
    "Late commands": Conditions(delay=0.12),
    "Higher output and delay": Conditions(power=1.11, delay=0.10),
}


def traces(path, task, build):
    if build.family not in ("pair", "chain", "comet", "twin") or task["bench"] != "ramp":
        return None
    model = projected(path, build)
    d = read(path)
    course = terrain("ramp", task["level"], model, d.get("start_gap_mm"))
    rows = simulate(
        [record(model, course, d["motor_program"], conditions, trace=True) for conditions in CASES.values()]
    )
    reports = []
    for (name, condition), result in zip(CASES.items(), rows, strict=True):
        t = result.pop("trace")
        unpack = []
        angle = [0.0, 0.0]
        last = None
        for sample in t:
            if last:
                for i, key in enumerate(("rear_rad_s", "front_rad_s")):
                    angle[i] += 0.5 * (last[key] + sample[key]) * (sample["t_s"] - last["t_s"])
            # Record every other sample after integrating both angular rates.
            if not unpack or sample["t_s"] > unpack[-1][0] + 0.039 or sample is t[-1]:
                unpack.append(
                    [
                        round(x, 6)
                        for x in (
                            sample["t_s"],
                            sample["x_m"],
                            sample["z_m"],
                            sample["pitch_rad"],
                            angle[0] % (2 * math.pi),
                            angle[1] % (2 * math.pi),
                            sample["speed_m_s"],
                            sample["command"],
                        )
                    ]
                )
            last = sample
        reports.append({"name": name, "conditions": asdict(condition), "result": result, "samples": unpack})
    return {
        "design_sha256": sha(path),
        "native_sha256": sha(ROOT / "native/terrain.cpp"),
        "course": course,
        "model": model,
        "fields": ["time_s", "x_m", "z_m", "pitch_rad", "rear_rad", "front_rad", "velocity_x_m_s", "command"],
        "scenarios": reports,
        "scope": "Planar contact projection. Wheel phases use integrated sampled angular velocity.",
    }
