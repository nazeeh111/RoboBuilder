"""Independent 3-D solver. No inverse fit or approximate integration code is shared."""

from __future__ import annotations

from math import exp

import numpy as np

from forge.io import require


def scene(g, p, s, dt):
    _start, _, bar, length, payload, mb, kind, shift, ip, gate, mu, rebound, k, d, k_gate, d_gate = g[:16]
    if kind != 3:
        shift = 0.0
    mass = mb + (0.0 if kind == 1 else payload)
    ycom = mb * bar / 2 + (0.0 if kind == 1 else payload * length)
    xcom = shift * payload
    iz = mb * bar**2 / 3 + (0.0 if kind == 1 else ip + payload * (length**2 + shift**2))
    for eye, moving in zip(s.reshape(-1, 6), g[16:], strict=True):
        if eye[4] > 0:
            mass += moving
            ycom -= eye[3] * moving
            iz += eye[3] ** 2 * moving
    iz -= (ycom**2 + xcom**2) / mass
    require(iz > 0, "impossible link inertia")
    at = length * 0.62
    child = ""
    if kind == 1:
        child = f"""
        <body name="wrist" pos="0 {-at} 0">
           <joint name="flex" axis="0 0 1" stiffness="{k}" damping="{d}"/>
           <inertial pos="0 {at - length} 0" mass="{payload}" diaginertia="{ip * 0.65} {ip * 0.65} {ip}"/>
        </body>"""
    other = touch = ""
    if kind == 2:
        touch = f'<geom type="sphere" size=".008" pos="0 {-bar * 0.79} 0"/>'
        other = f"""
        <body name="gate">
           <joint name="push" axis="0 0 1" springref="{gate}" stiffness="{k_gate}" damping="{d_gate}"/>
           <inertial pos="0 0 0" mass=".07" diaginertia=".0005 .0005 .0009"/>
           <geom type="sphere" size=".009" pos="0 {-bar * 0.79} 0"/>
        </body>"""
    base = lever = cord = ""
    for index, (x, y, bx, by, stiff, free) in enumerate(s.reshape(-1, 6)):
        if stiff <= 0:
            continue
        base += f'<site name="a{index}" pos="{x} {y} 0"/>'
        lever += f'<site name="b{index}" pos="{bx} {by} 0"/>'
        cord += f"""<spatial stiffness="{stiff}" damping=".03" springlength="0 {free}">
           <site site="a{index}"/><site site="b{index}"/>
        </spatial>"""
    return f"""<mujoco>
      <compiler angle="radian" />
      <option gravity="0 -9.81 0" timestep="{dt}" integrator="implicitfast" cone="elliptic" iterations="40"/>
      <default><geom solref=".006 {1 - rebound}" friction="{mu} .005 .0001"/></default>
      <worldbody>
        {base}
        <body name="rocker">
          <joint name="shaft" axis="0 0 1" armature="{p[0]}" damping="{p[4] + p[12]}" frictionloss="{p[5]}"/>
          <inertial mass="{mass}" pos="{xcom / mass} {-ycom / mass} 0" diaginertia="{iz * 0.63} {iz * 0.63} {iz}"/>
          {lever}{touch}{child}
        </body>
        {other}
      </worldbody>
      <tendon>{cord}</tendon>
    </mujoco>"""


def simulate(geometry, parameters, rods, command, goal, law, steps=10):
    import mujoco as mj

    require(mj.__version__ == "3.12.0", "different MuJoCo build")
    g, p, s, u = [np.array(x, float) for x in (geometry, parameters, rods, command)]
    dt = 0.01 / steps
    m = mj.MjModel.from_xml_string(scene(g, p, s, dt))
    data = mj.MjData(m)
    data.qpos[0] = g[0]
    if g[6] == 2:
        data.qpos[1] = g[9]
    mj.mj_forward(m, data)
    sensed = data.qpos[0]
    speed = current = heat = impulse = 0.0
    event = False
    out = np.zeros(((len(u) - 1) * steps + 1, 10))
    times = np.clip((np.arange(len(out)) * dt - p[6]) * 100, 0, len(u) - 1)
    ki, lo, hi, rate, bias, quantum = law
    correction = 0.0
    torque = p[3]
    rest = s.reshape(-1, 6)
    free = rest[rest[:, 4] > 0, 5]
    for i, stamp in enumerate(times):
        q = data.qpos[0]
        j, i_sub = divmod(i, steps)
        if ki and i_sub == 0 and j < len(u) - 1:
            measurement = q + bias
            if quantum:
                measurement = round(measurement / quantum) * quantum
            correction += 0.01 * (ki * (goal[j] - measurement) - 0.32 * correction)
            requested = command[j + 1] + np.clip(correction, -np.pi / 12, np.pi / 12)
            u[j + 1] = min(hi, u[j] + rate * 0.01, max(lo, u[j] - rate * 0.01, requested))
            correction = u[j + 1] - command[j + 1]
        left = min(len(u) - 2, int(stamp))
        ref = (left + 1 - stamp) * u[left] + (stamp - left) * u[left + 1]
        v = data.qvel[0]
        sensed = min(max(sensed, q - p[13]), q + p[13])
        speed += (v - speed) * (1 - exp(-dt / max(1e-9, p[7])))
        err = ref - sensed - p[11]
        effort = p[1] * (err - min(p[8], max(-p[8], err))) - p[2] * speed
        limit = torque * max(0.48, 1.0 - heat * p[14])
        current += (min(limit, max(-limit, effort)) - current) * (1 - exp(-dt / max(1e-9, p[15])))
        heat += dt / 0.18 * ((current / torque) ** 2 - heat)
        data.qfrc_applied[0] = current + p[10]
        # Dry friction is solved as a constraint, rather than a velocity offset.
        m.dof_frictionloss[0] = (p[5] * (1 + p[16] * exp(-v * v / 0.16)) + p[9] * abs(current)) * (
            1 + p[17] if v > 0 else 1 - p[17]
        )
        if data.ncon:
            event = True
            contact = np.zeros(6)
            mj.mj_contactForce(m, data, 0, contact)
            impulse += max(0.0, contact[0]) * dt
        out[i] = (
            q,
            v,
            current,
            q + data.qpos[1] if g[6] == 1 else q,
            g[1] * (data.qpos[1] - g[9]) if g[6] == 2 else 0.0,
            event,
            impulse,
            limit,
            bool(len(free) and np.any(data.ten_length < free)),
            u[j],
        )
        if i < len(out) - 1:
            mj.mj_step(m, data)
    require(
        np.isfinite(out).all()
        and not data.warning.number.any()
        and abs(data.time - (len(u) - 1) * 0.01) < 1e-6,
        "solver warning or reset",
    )
    return out
