"""Independent evaluation of a frozen program. Do not import the designer or its forecasts."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from forge.joint.task import RAD


@dataclass(frozen=True)
class World:
    """Unobserved effects outside a rigid servo model. SI values on the output side."""

    plant: tuple
    kind: int = 0
    mass_scale: float = 1.0
    bar_scale: float = 1.0
    eccentric: float = 0.0
    finger_rad: float = 0.0
    contact_mu: float = 0.38
    restitution: float = 0.08
    wrist_k: float = 3.6
    wrist_d: float = 0.07
    gate_k: float = 0.087
    gate_d: float = 0.007
    play: float = 0.004
    sag: float = 0.1
    rise: float = 0.006
    breakaway: float = 0.22
    asymmetry: float = 0.13
    stiffness: float = 1.0
    tolerance: tuple = (0.0, 0.0, 0.0, 0.0)
    initial: float = 0.0
    reader_bias: float = 0.0
    reader_quantum: float = 0.0

    def record(self):
        return asdict(self)


def conditions(rig, program, w):
    """Only the judge knows these parameters. Mount errors are constant across a matched trial."""
    l = rig.link
    excursions = (y - rig.relative_motion[0][1] for _, y in rig.relative_motion)
    sign = 1 if max(excursions, key=abs) >= 0 else -1
    # The tool centre shifts with a mounting error. Each independent solver builds its own bodies.
    geometry = [
        rig.relative_motion[0][1] * RAD + w.initial,
        sign,
        l.bar,
        l.reach * w.bar_scale,
        l.mass * w.mass_scale,
        l.bar_mass,
        w.kind,
        w.eccentric,
        l.inertia,
        w.finger_rad,
        w.contact_mu,
        w.restitution,
        w.wrist_k,
        w.wrist_d,
        w.gate_k,
        w.gate_d,
        *[rig.eye_kg(e) for e in program.eyes],
        *([0.0] * (2 - len(program.eyes))),
    ]
    rods = rig.rods(program.eyes).reshape(2, 6)
    for i, s in enumerate(rods):
        if not s[4]:
            continue
        dx, dy, dz, dl = w.tolerance
        s[:2] += [dx, dy] if i == 0 else [-dx, -dy]
        s[3] -= dz
        s[4] *= w.stiffness
        s[5] += dl
    params = list(w.plant)
    params[1] *= program.gains[0]
    params[2] *= program.gains[1]
    return geometry, params + [w.play, w.sag, w.rise, w.breakaway, w.asymmetry], rods.ravel(), program.command


def run(rig, program, w, engine, steps=10):
    if engine == "box":
        from .box import simulate
    elif engine == "mj":
        from .mj import simulate
    else:
        raise ValueError("unknown engine")
    program.verify(rig)
    law = np.array([program.integral, *rig.stroke, rig.slew * RAD, w.reader_bias, w.reader_quantum])
    return simulate(*conditions(rig, program, w), rig.profile()[0], law, steps=steps)


def score(rig, program, w, y):
    """Independent, full-rate check of motion, hold, collision and peak spring extension."""
    dt = rig.duration / (len(y) - 1)
    t = np.arange(len(y)) * dt
    ref = np.zeros_like(t)
    for (st, q), (end, r) in zip(rig.relative_motion, rig.relative_motion[1:]):
        x = np.clip((t - st) / (end - st), 0.0, 1.0)
        ref = np.where(t >= st - 1e-9, q + (r - q) * x**3 * (10.0 - 15.0 * x + 6.0 * x * x), ref)
    angle = y[:, 0] / RAD
    error = abs(ref - angle)
    hold = t >= rig.last - 1e-7
    limits = [rig.angle_deg, rig.peak_deg, rig.hold_deg, rig.speed_deg]
    metrics = [
        float(np.mean(error)),
        float(np.max(error)),
        float(np.max(error[hold])),
        float(np.max(abs(y[hold, 1])) / RAD),
    ]
    fail = [
        key
        for key, val, threshold in zip(("tracking", "peak", "hold", "settling"), metrics, limits, strict=True)
        if val > threshold
    ]
    if min(y[:, 0]) < rig.limits[0] or max(y[:, 0]) > rig.limits[1]:
        fail.append("travel")
    # The servo interpolates linearly between sent points. Audit the *issued* series.
    stride = round(0.01 / dt)
    issued = y[::stride, 9]
    if (
        issued.min() < rig.stroke[0] - 1e-8
        or issued.max() > rig.stroke[1] + 1e-8
        or np.max(abs(np.diff(issued))) > rig.slew * RAD * 0.01 + 1e-8
    ):
        fail.append("drive constraints")
    if y[:, 8].any():
        fail.append("slack")
    if w.kind == 2 and (not y[:, 5].any() or max(y[:, 4]) < 0.14):
        fail.append("missed contact")
    if w.kind == 1 and max(abs(y[:, 3] - y[:, 0])) > 35 * RAD:
        fail.append("tool deflection")
    _, _, rods, _ = conditions(rig, program, w)
    forces = []
    for eye, s in zip(program.eyes, rods.reshape(2, 6)):
        x = s[2] * np.cos(y[:, 0]) - s[3] * np.sin(y[:, 0])
        h = s[3] * np.cos(y[:, 0]) + s[2] * np.sin(y[:, 0])
        extension = np.hypot(x - s[0], h - s[1]) - s[5]
        spring = rig.stock[eye.code]
        forces.append(float(max(extension) * s[4]))
        if min(extension) < 0.0 or max(extension) > spring.travel * 0.001 or forces[-1] > spring.rated:
            fail.append("spring limit")
    energy = float(np.sum(np.maximum(0.0, y[:-1, 2] * np.diff(y[:, 0]))))
    return {
        "passed": not fail,
        "failures": fail,
        "mean_deg": round(metrics[0], 5),
        "peak_deg": round(metrics[1], 5),
        "hold_deg": round(metrics[2], 5),
        "speed_deg_s": round(metrics[3], 5),
        "final_deg": round(float(angle[-1]), 5),
        "shaft_work_J": round(energy, 6),
        "touched": bool(y[:, 5].any()),
        "push_deg": round(float(np.max(y[:, 4]) / RAD), 5),
        "force_N": [round(x, 4) for x in forces],
    }


def watch(rig, program, w, engine, steps=10):
    y = run(rig, program, w, engine, steps)
    return score(rig, program, w, y), y
