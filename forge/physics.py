"""Projection of stock, two-axle robots and official courses to a planar stress test."""

from __future__ import annotations

import math
import os
import random
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from robobuilder import courses
from robobuilder.core.design import Design, compute_stats, place

from .io import ROOT, require, sha

SCREENS = ("ramp", "gap", "gap_drop", "steps", "bumps", "wall", "bridge", "seesaw")
RESULT = (
    "progress",
    "reach_s",
    "positive_work_J",
    "slip_m",
    "peak_pitch_rad",
    "penetration_m",
    "final_margin_m",
    "peak_normal_N",
    "duration_s",
)
TRACE = ("t_s", "x_m", "z_m", "pitch_rad", "speed_m_s", "rear_rad_s", "front_rad_s", "plank_rad", "command")


@dataclass(frozen=True)
class Conditions:
    dt: float = 0.001
    grip: float = 0.82
    power: float = 1.0
    drag: float = 0.035
    delay: float = 0.0
    skid: float = 0.38
    shift: float = 0.0
    compliance: float = 0.01


def ensemble(seed: int, count: int):
    """Deliberately broad sensitivity ranges. These draws have no probability-of-reality meaning."""
    require(1 <= count <= 1024, "ensemble size out of range")
    rng = random.Random(seed)
    yield Conditions()
    for _ in range(count - 1):
        yield Conditions(
            grip=rng.uniform(0.59, 1.04),
            power=rng.uniform(0.78, 1.09),
            drag=rng.uniform(0.016, 0.061),
            delay=rng.uniform(0, 0.09),
            skid=rng.uniform(0.27, 0.5),
            shift=rng.uniform(-0.004, 0.004),
            compliance=rng.uniform(0.002, 0.04),
        )


def compile_engine(directory=None):
    src = ROOT / "native/terrain.cpp"
    folder = Path(directory or ROOT / "out/bin")
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"terrain-{sha(src)[:16]}-{sys.platform}"
    if not dest.is_file():
        stage = dest.with_name(dest.name + f".{os.getpid()}")
        subprocess.run(
            ["c++", "-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror", str(src), "-o", str(stage)],
            check=True,
        )
        stage.replace(dest)
    return dest


def profile(path):
    d = Design.load(str(path))
    s = compute_stats(d, place(d))
    require(
        len(s["axle_x_mm"]) == 2 and s["drive"] in ("4WD", "RWD"),
        "planar solver needs a wheeled two-axle design",
    )
    cx, _, cz = s["com_mm"]
    motor = s["motor_part"]
    # Stall torque and motor speed from the released learned and catalogue models.
    torque = {"99499c01": 0.157818, "58120c01": 0.097165}.get(motor, s["motor_stall_torque_nm"])
    omega = 50.0 if motor == "58120c01" else s["motor_no_load_rpm"] * math.pi / 30
    return {
        "mass": s["mass_g"] / 1000,
        "radius": s["wheel_radius_mm"] / 1000,
        "base": s["wheelbase_mm"] / 1000,
        "front_weight": float(s["load_front_frac"]),
        "height": (cz - s["ground_z_mm"]) / 1000,
        "clearance": s["ground_clearance_mm"] / 1000,
        "front": (s["front_x_mm"] - cx) / 1000,
        "back": (cx - s["rear_x_mm"]) / 1000,
        "motors": s["n_motors"],
        "driven": 1 if s["drive"] == "RWD" else 2,
        "ratio": abs(s["gear_ratio"]),
        "torque": torque,
        "omega": omega,
        "efficiency": 0.65 if d.chains else 0.74,
        "track": s["track_mm"] / 1000,
        "tyre_width": s["wheel_width_mm"] / 1000,
    }


def terrain(bench, level, robot, gap_mm=None):
    require(bench in SCREENS or bench == "flat", f"{bench} needs 3-D physics")
    task = courses.task(bench if bench != "flat" else "ramp", level)
    p = task["params"]
    start = -task["start"]["front_x"] if gap_mm is None else gap_mm * 0.001
    goal = task["goal"]["x_min"]
    finish_z = 0
    floor = task["floor_z_m"] - task["start"]["surface_z"] - 0.001
    stop = 2.0
    hx = hz = angle = inertia = 0.0
    lines = []

    def add(x, y, x2, y2, radius=0, grip=1, hinge=0):
        lines.append([x, y, x2, y2, radius, grip, hinge])

    add(-task["start"]["approach_board_mm"] * 0.001, 0, 0, 0)
    if bench == "ramp":
        finish_z = p["rise_m"]
        top = p["plateau_x_m"]
        stop = top + next(s["size"][0] for s in task["shapes"] if s["name"] == "plateau")
        add(0, 0, 0, p["foot_lip_mm"] / 1000)
        add(0, p["foot_lip_mm"] / 1000, *p["panel_top_corner_m"], grip=0.90)
        add(top, finish_z, stop, finish_z)
    elif bench in ("gap", "gap_drop", "bridge", "seesaw"):
        if bench == "bridge":
            width = p["plank_width_mm"] * 0.001
            top = p["plank_length_m"]
            if robot["track"] - robot["tyre_width"] < width:
                add(0, 0, top, 0)
        elif bench == "seesaw":
            top = p["platform_gap_mm"] * 0.001
            width = p["plank_width_mm"] * 0.001
            if robot["track"] - robot["tyre_width"] < width:
                hx, hz = top / 2, (p["axle_z_mm"] - p["platform_mm"]) / 1000
                angle = math.radians(p["tilt_deg"])
                length = p["plank_length_m"]
                inertia = p["plank_g"] * 0.001 * length**2 / 12
                add(-length / 2, 0.010, length / 2, 0.010, hinge=1)
        else:
            top = p["gap_mm"] / 1000
            finish_z = -p.get("drop_mm", 0) / 1000
        stop = top + next(
            (s["size"][0] for s in task["shapes"] if s["name"] in ("platform_goal", "platform_landing")),
            0.456,
        )
        add(0, floor, 0, 0)
        add(top, floor, top, finish_z)
        add(top, finish_z, stop, finish_z)
    elif bench == "steps":
        height = p["step_mm"] * 0.001
        finish_z = p["count"] * height
        for index in range(p["count"]):
            x, z = index * p["tread_m"], index * height
            add(x, z, x, z + height)
            stop = x + (p["tread_m"] if index < p["count"] - 1 else 0.352)
            add(x, z + height, stop, z + height)
    elif bench in ("wall", "bumps", "flat"):
        add(0, 0, stop, 0)
        if bench == "wall":
            h, width = p["height_mm"] * 0.001, p["thickness_mm"] * 0.001
            add(0, 0, 0, h)
            add(0, h, width, h)
            add(width, h, width, 0)
        if bench == "bumps":
            # Conservative union of the two tyre paths. No credit for straddled rods.
            goal -= robot["back"]
            for rod in task["shapes"]:
                if rod["kind"] != "cylinder":
                    continue
                x, y, z = rod["pos"]
                radius, half = rod["size"]
                if abs(abs(y) - robot["track"] / 2) <= half + robot["tyre_width"] / 2:
                    add(x, z, x, z, radius, grip=0.70)
    return [start, goal, finish_z, floor, task["time_limit_s"], stop, hx, hz, angle, inertia], lines


def record(robot, course, program, condition=Conditions(), trace=False):
    surface, segments = course
    values = [
        robot[k]
        for k in (
            "mass",
            "radius",
            "base",
            "front_weight",
            "height",
            "clearance",
            "front",
            "back",
            "motors",
            "driven",
            "ratio",
            "torque",
            "omega",
            "efficiency",
        )
    ]
    values += [*surface, *asdict(condition).values(), int(trace), len(segments)]
    for segment in segments:
        values += segment
    values.append(len(program))
    for event in program:
        require(set(event) <= {"t", "motor", "level", "note"}, "only absolute-time controls supported")
        require(event["motor"] == "all" or robot["motors"] == 1, "independent drive needs MuJoCo")
        values += [event["t"], -8 if event["level"] == "brake" else event["level"]]
    require(all(math.isfinite(x) for x in values), "non-finite model input")
    return "RB1 " + " ".join(map(str, values))


def simulate(records, engine=None):
    if not records:
        return []
    result = subprocess.run(
        [str(engine or compile_engine())],
        input="\n".join(records) + "\n",
        capture_output=True,
        text=True,
        timeout=600,
    )
    require(result.returncode == 0, "native simulation error: " + result.stderr.strip())
    outcomes, trace = [], []
    for line in result.stdout.splitlines():
        data = line.split()
        if data[0] == "T":
            trace.append(dict(zip(TRACE, map(float, data[1:]), strict=True)))
        else:
            require(data[0] == "R", "malformed solver result")
            item = dict(zip(RESULT, map(float, data[2:]), strict=True))
            require(all(math.isfinite(x) for x in item.values()), "non-finite trajectory")
            item.update(reason=data[1], passed=data[1] == "pass")
            if trace:
                item["trace"] = trace
                trace = []
            outcomes.append(item)
    require(len(outcomes) == len(records) and not trace, "truncated solver batch")
    return outcomes
