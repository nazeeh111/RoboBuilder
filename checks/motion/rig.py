"""Camera and hidden judge for the transfer experiment. No planner imports this module."""

from __future__ import annotations

import math
from xml.etree import ElementTree as ET

from checks.spatial import scene, xyz
from forge.io import ROOT, read, require
from forge.repair.video import HORIZON


def custom_scene(item, drawing, condition, side, yaw, dt):
    """Keep the independent spatial rig, replace its board and account for the small drive."""
    # Use the original scene generator to keep contact solver settings identical.
    root = ET.fromstring(scene(item, "nominal", (condition, 0, 0), dt))
    world = root.find("worldbody")
    for old in list(world.findall("geom")):
        world.remove(old)

    def floor(name, kind, center, angle, dimensions, mu):
        # Rotate the top face up the incline about the negative Y axis.
        q = [math.cos(angle / 2), 0, -math.sin(angle / 2), 0]
        if kind == "cylinder":
            q = [math.sqrt(0.5), math.sqrt(0.5), 0, 0]
        geom = ET.Element(
            "geom",
            name=name,
            type=kind,
            pos=xyz(center),
            size=xyz(dimensions),
            quat=xyz(q),
            priority="1",
            friction=xyz([condition.grip * mu, 0.00028, 0.00005]),
        )
        world.insert(0, geom)

    for i, (start, end) in enumerate(drawing.paths()):
        x, z = start
        x1, z1 = end
        length = math.hypot(x1 - x, z1 - z) * 0.001
        t = math.atan2(z1 - z, x1 - x)
        # A 4.8 mm board beneath each measured surface, with a 304 mm width.
        center = [(x + x1) / 2000 + 0.0024 * math.sin(t), 0, (z + z1) / 2000 - 0.0024 * math.cos(t)]
        floor(f"board{i}", "box", center, t, [length / 2, 0.152, 0.0024], 0.90 if z != z1 else 1.0)
    for i, (x, r) in enumerate(drawing.ridges):
        floor(f"rib{i}", "cylinder", [x * 0.001, 0, 0], 0, [r * 0.001, 0.152], 0.90)

    m = item["model"]
    frame = world.find("body")
    frame.set("pos", xyz([-item["course"][0][0] - condition.shift - m["front"], side, m["height"] + 0.00002]))
    frame.set("quat", xyz([math.cos(yaw / 2), 0, 0, math.sin(yaw / 2)]))
    inventory = read(ROOT / "robobuilder/core/data/inventory.json")["parts"]
    wheel_mass = inventory[item["wheel"]]["unit_mass_g"] / 1000
    sprung = m["mass"] - 4 * wheel_mass
    require(sprung > 0, "negative chassis mass")
    cx = 2 * wheel_mass * m["base"] * (2 * m["front_weight"] - 1) / sprung
    cz = 4 * wheel_mass * (m["height"] - m["radius"]) / sprung
    box = frame.find("geom")
    box.set("pos", xyz([cx, 0, cz]))
    box.set("size", xyz([m["base"] / 2, 0.035, m["height"] + cz - m["clearance"]]))
    box.set("mass", str(sprung))
    for geom in frame.findall("body/geom"):
        geom.set("mass", str(wheel_mass))
    return ET.tostring(root, encoding="unicode")


def run(item, drawing, condition, dt=0.001, *, legacy=None, placement=None, transform=None, contact=None):
    """Sample the trajectory every 25 ms and form an 8 Hz camera with no text telemetry."""
    import mujoco as mj
    import numpy as np

    require((legacy is None) != (placement is None), "choose one scene")
    xml = (
        scene(item, *legacy, dt)
        if legacy is not None
        else custom_scene(item, drawing, condition, *placement, dt)
    )
    if transform is not None:
        xml = transform(xml)
    model = mj.MjModel.from_xml_string(xml)
    data = mj.MjData(model)
    m = item["model"]
    require(abs(mj.mj_getTotalmass(model) - m["mass"]) < 1e-7, "mass drift")
    mj.mj_forward(model, data)
    commands = []
    for event in item["program"]:
        level = event["level"]
        scale = 0 if level == "brake" else (level / 7) ** 0.87411069
        when = round((event["t"] + (condition.delay if event["t"] else 0)) / dt)
        commands.append((when, scale * condition.power * m["omega"] / m["ratio"]))
    cursor = step = 0
    stride = round(0.025 / dt)
    require(dt in (0.001, 0.0005) and stride * dt == 0.025, "bad clock")
    goal = drawing.goal / 1000
    landing = drawing.edge / 1000
    height = drawing.crest[1] / 1000
    reached = None
    last = -1.0
    progressed = 0.0
    verdict = "timeout"
    poses = []
    wheel_ids = [model.geom(f"w{i}{j}").id for i in range(2) for j in range(2)]
    while step * dt <= 15.01:
        now = step * dt
        if step % stride == 0:
            if contact is not None:
                contact(model, data, now)
            x, y, z = data.qpos[:3]
            require(
                np.isfinite(data.qpos).all()
                and abs(data.time - now) < 1e-6
                and not any(w.number for w in data.warning),
                "invalid integration",
            )
            a, b, d, e = data.qpos[3:7]
            up = 1 - 2 * (b * b + d * d)
            forward = 1 - 2 * (d * d + e * e)
            yaw = 2 * (b * d + a * e)
            if step % (5 * stride) == 0 and len(poses) < HORIZON:
                pitch = math.atan2(2 * (b * e - a * d), forward)
                poses.append(
                    [
                        round(float(x) * 200),
                        round(float(z) * 200),
                        round(pitch * 1000),
                        round(float(data.qpos[7] % (2 * math.pi)) * 1000),
                    ]
                )
            if x > last + 0.003:
                last = x
                progressed = now
            half = (m["track"] + m["tyre_width"]) / 2
            side = abs(y) + abs(yaw) * max(m["back"], m["front"]) + abs(forward) * half
            if up < math.cos(math.radians(60)):
                verdict = "tip"
                break
            if side > 0.152:
                verdict = "edge"
                break
            if x + m["front"] + abs(yaw) * half > landing:
                verdict = "overrun"
                break
            if z < (m["radius"] - 0.008 if legacy else -0.080):
                verdict = "drop"
                break
            arrived = x - m["back"] - abs(yaw) * half >= goal and z >= height + m["height"] - 0.004
            if legacy is None and arrived:
                # Update kinematics to the sampled state, including the four individual wheel centres.
                mj.mj_fwdPosition(model, data)
                feet = data.geom_xpos[wheel_ids]
                arrived = bool(
                    np.all(
                        (feet[:, 0] >= goal - 0.010)
                        & (feet[:, 0] <= landing)
                        & (np.abs(feet[:, 1]) <= 0.152 - m["tyre_width"] / 2)
                        & (np.abs(feet[:, 2] - height - m["radius"]) <= 0.006)
                    )
                )
            if reached is None and arrived:
                reached = now
            if reached is not None and not arrived:
                verdict = "rollback"
                break
            if reached is not None and now - reached >= 5:
                verdict = "pass"
                break
            if reached is None and now - progressed > 4:
                verdict = "stall"
                break
            if reached is None and now >= 10:
                break
        while cursor < len(commands) and commands[cursor][0] <= step:
            data.ctrl[:] = commands[cursor][1]
            cursor += 1
        end = (step // stride + 1) * stride
        if cursor < len(commands):
            end = min(end, commands[cursor][0])
        require(end > step, "command clock drift")
        mj.mj_step(model, data, nstep=end - step)
        step = end
    return {"reason": verdict, "reached_s": None if reached is None else round(reached, 4)}, poses
