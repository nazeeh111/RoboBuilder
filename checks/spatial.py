"""A separate spatial stress rig to detect reliance on the planar generator.

Original engine geometry and validation remain untouched. This small MJCF
has a free chassis, two rigid wheelsets, two actuators and a fixed ramp.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.active import catalogue
from forge.evidence import SPLIT
from forge.io import ROOT, read, require, save, digest
from forge.physics import Conditions
from checks.rescue import cells

START = "pair-96-8x24-d4"


def xyz(v):
    return " ".join(f"{x:.11g}" for x in v)


def initial(name):
    if name == "nominal":
        return 0.0, 0.0
    g = Random("spatial-v1/" + name)
    return g.uniform(-0.008, 0.008), math.radians(g.uniform(-3.0, 3.0))


def scene(item, name, world, dt):
    c, lip, short = world
    side, yaw = initial(name)
    m = item["model"]
    require(m["driven"] == 2 and m["motors"] == 2 and m["ratio"] == 3, "unsupported transmission")
    _, segments = item["course"]
    a, _, b, _, _, _, _ = segments[0]
    x0, z0, x1, z1, *_ = segments[2]
    z0 += lip
    crest, height, edge, *_ = segments[3]
    edge += short
    length = math.hypot(x1 - x0, z1 - z0)
    theta = math.atan2(z1 - z0, x1 - x0)
    width = 0.304
    half = width / 2
    thickness = 0.0048
    board = []

    def box(part, center, size, angle, coefficient):
        q = [math.cos(angle / 2), 0, -math.sin(angle / 2), 0]
        board.append(
            f'<geom name="{part}" type="box" pos="{xyz(center)}" size="{xyz(size)}" '
            f'quat="{xyz(q)}" priority="1" friction="{coefficient} 0.00028 0.00005"/>'
        )

    box("runup", ((a + b) / 2, 0, -0.01), ((b - a) / 2, half, 0.01), 0, c.grip)
    box(
        "ramp",
        ((x0 + x1 + thickness * math.sin(theta)) / 2, 0, (z0 + z1 - thickness * math.cos(theta)) / 2),
        (length / 2, half, thickness / 2),
        theta,
        c.grip * 0.9,
    )
    box("landing", ((crest + edge) / 2, 0, height / 2), ((edge - crest) / 2, half, height / 2), 0, c.grip)
    radius = m["radius"]
    gap = item["course"][0][0] + c.shift
    rear = -m["base"] * m["front_weight"]
    front = rear + m["base"]
    wheel_mass = (
        read(ROOT / "robobuilder/core/data/inventory.json")["parts"]["32020c01"]["unit_mass_g"] / 1000
    )
    sprung = m["mass"] - 4 * wheel_mass
    # Locate the sprung mass so that total centre of mass matches the part inventory.
    cx = -2 * wheel_mass * (rear + front) / sprung
    cz = 4 * wheel_mass * (m["height"] - radius) / sprung
    axles = []
    drives = []
    maximum = m["torque"] * m["ratio"] * m["efficiency"]
    kv = maximum * m["ratio"] / m["omega"]
    drag = c.drag * m["mass"] * 9.81 * radius / 2
    for index, x in enumerate((rear, front)):
        tyres = []
        for i, sign in enumerate((-1, 1)):
            tyres.append(
                f'<geom name="w{index}{i}" type="cylinder" pos="0 {sign * m["track"] / 2} 0" '
                f'size="{radius} {m["tyre_width"] / 2}" quat=".70710678 .70710678 0 0" mass="{wheel_mass}"/>'
            )
        axles.append(
            f'<body name="axle{index}" pos="{x} 0 {radius - m["height"]}">'
            f'<joint name="j{index}" type="hinge" axis="0 1 0" armature="{0.000086 * m["ratio"] ** 2}" '
            f'frictionloss="{drag}"/>{"".join(tyres)}</body>'
        )
        drives.append(
            f'<velocity joint="j{index}" kv="{kv}" forcelimited="true" forcerange="{-maximum} {maximum}"/>'
        )
    start = xyz([-gap - m["front"], side, m["height"] + 0.00002])
    orientation = xyz([math.cos(yaw / 2), 0, 0, math.sin(yaw / 2)])
    half_z = m["height"] + cz - m["clearance"]
    xml = f"""<mujoco model="Ridge spatial stress test">
    <option timestep="{dt}" integrator="implicitfast" cone="elliptic" iterations="30" tolerance="1e-9"/>
    <default><geom solref=".006 1" solimp=".92 .97 .001" condim="4" friction=".8 .00028 .00005"/></default>
    <worldbody>
    {"".join(board)}
    <body name="frame" pos="{start}" quat="{orientation}">
      <freejoint/>
      <geom name="chassis" type="box" pos="{cx} 0 {cz}" size="{m["base"] / 2} .035 {half_z}" mass="{sprung}"/>
      {"".join(axles)}
    </body>
    </worldbody>
    <actuator>{"".join(drives)}</actuator>
    </mujoco>"""
    return xml


def trial(item, name, world, dt=0.001):
    import mujoco as mj
    import numpy as np

    c, _, short = world
    m = item["model"]
    model = mj.MjModel.from_xml_string(scene(item, name, world, dt))
    data = mj.MjData(model)
    require(abs(mj.mj_getTotalmass(model) - m["mass"]) < 1e-7, "mass drift")
    mj.mj_forward(model, data)
    target = item["course"][0]
    goal, landing = target[1], target[5] + short
    commands = []
    for e in item["program"]:
        scale = 0 if e["level"] == "brake" else (e["level"] / 7) ** 0.87411069
        when = round((e["t"] + (c.delay if e["t"] else 0)) / dt)
        commands.append((when, scale * c.power * m["omega"] / m["ratio"]))
    cursor = 0
    step = 0
    stride = round(0.025 / dt)
    pixels = []
    fwd = -1.0
    progress_t = 0.0
    roll = 0.0
    lateral = 0.0
    reached = None
    reason = "timeout"
    while step * dt <= target[4] + 5.01:
        now = step * dt
        if step % stride == 0:
            x, y, z = data.qpos[:3]
            require(
                np.isfinite(data.qpos).all()
                and abs(data.time - now) < 1e-6
                and not any(w.number for w in data.warning),
                "numerical warning",
            )
            a, b, d, e = data.qpos[3:7]
            up = 1 - 2 * (b * b + d * d)
            forward = 1 - 2 * (d * d + e * e)
            yaw = 2 * (b * d + a * e)
            bank = 2 * (d * e - a * b)
            roll = max(roll, abs(math.degrees(math.asin(max(-1, min(1, bank))))))
            lateral = max(lateral, abs(y))
            if step % (stride * 5) == 0:
                pixels.append(round(float(x) * 200))
            if x > fwd + 0.003:
                fwd = x
                progress_t = now
            width = (m["track"] + m["tyre_width"]) / 2
            outboard = abs(y) + abs(yaw) * max(m["back"], m["front"]) + abs(forward) * width
            if up < math.cos(math.radians(60)):
                reason = "tip"
                break
            if outboard > 0.152:
                reason = "edge"
                break
            if z < m["radius"] - 0.008:
                reason = "drop"
                break
            if x + m["front"] + abs(yaw) * width > landing:
                reason = "overrun"
                break
            arrived = x - m["back"] - abs(yaw) * width >= goal and z >= target[2] + m["height"] - 0.004
            if reached is None and arrived:
                reached = now
            if reached is not None and not arrived:
                reason = "rollback"
                break
            if reached is not None and now - reached >= 5.0:
                reason = "pass"
                break
            if reached is None and now - progress_t > 4:
                reason = "stall"
                break
            if reached is None and now >= target[4]:
                break
        while cursor < len(commands) and commands[cursor][0] <= step:
            data.ctrl[:] = commands[cursor][1]
            cursor += 1
        end = (step // stride + 1) * stride
        if cursor < len(commands):
            end = min(end, commands[cursor][0])
        require(end > step, "stuck command clock")
        mj.mj_step(model, data, nstep=end - step)
        step = end
    passed = reason == "pass"
    label = (
        "pass"
        if passed
        else "tip"
        if reason == "tip"
        else (
            "long"
            if max(pixels) / 200 > goal + m["back"] + 0.05
            else "short"
            if max(pixels) / 200 > goal + m["back"] - 0.12
            else "blocked"
        )
    )
    return {
        "passed": passed,
        "reason": reason,
        "camera": label,
        "track_px": pixels,
        "approach_frame": next((i for i, v in enumerate(pixels) if v >= 40), 80),
        "reach_s": None if reached is None else round(reached, 4),
        "lateral_mm": round(float(lateral) * 1000, 2),
        "roll_deg": round(float(roll), 2),
    }


def smoke(controls, out):
    import mujoco as mj

    require(mj.__version__ == "3.12.0", "wrong spatial engine")
    item = controls[START]
    out.mkdir(parents=True, exist_ok=True)
    (out / "nominal.xml").write_text(scene(item, "nominal", (Conditions(), 0, 0), 0.001))
    for c in (Conditions(power=0), Conditions()):
        r = trial(item, "nominal", (c, 0, 0))
        print("SPATIAL_NOMINAL", c.power, json_line(r), flush=True)
        require(r["passed"] == bool(c.power), "nominal development control failed")


def json_line(item):
    import json

    return json.dumps(item, sort_keys=True, separators=(",", ":"))


def generate(out, export=False, dt=0.001, *, groups=None):
    controls, _ = catalogue(out / "programs")
    smoke(controls, out)
    worlds = cells()[0] if groups is None else groups
    primary, half = {}, {}
    for name, world in sorted(worlds.items()):
        primary[name] = {}
        reduced = name.endswith("/" + str(SPLIT["seeds"][0]))
        if reduced:
            half[name] = {}
        for key, item in sorted(controls.items()):
            primary[name][key] = trial(item, name, world, dt)
            if reduced:
                half[name][key] = trial(item, name, world, dt / 2)
            if export:
                print(
                    "SPATIAL_TRIAL",
                    json_line([name, key, primary[name][key], half.get(name, {}).get(key)]),
                    flush=True,
                )
    save(out / "oracle.json", primary)
    save(out / "half.json", half)
    print("SPATIAL_RESULT", digest(primary), digest(half), flush=True)
    return primary, half


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "out/spatial")
    parser.add_argument("--nominal", action="store_true")
    parser.add_argument("--export", action="store_true")
    opt = parser.parse_args()
    if opt.nominal:
        smoke(catalogue(opt.out / "programs")[0], opt.out)
    else:
        generate(opt.out, opt.export)
