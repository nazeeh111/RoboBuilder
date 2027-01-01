"""Necessary torque tests. A witness concerns an explicit model and motion, never universal safety."""

from __future__ import annotations

import numpy as np

from .response import SIZE, demand, disturbance, extend
from .task import RAD


def extrema(low, high):
    values = [np.sin(low), np.sin(high)]
    if low <= np.pi / 2 <= high:
        values.append(1.0)
    if low <= -np.pi / 2 <= high:
        values.append(-1.0)
    return min(values), max(values)


def holding_floor(rig, models):
    """Integrate the momentum equation across the *whole* final hold.

    Even an ideal controller cannot supply more than its cap. Grant the
    most favourable dry friction, damping, bias and entry/exit velocities.
    If the remaining torque is positive, changing software cannot satisfy
    this particular world's angle and velocity bounds without assistance.
    """
    end = rig.relative_motion[-1][1] * RAD
    s0, s1 = extrema(end - rig.hold_deg * RAD, end + rig.hold_deg * RAD)
    direction = 1 if s0 > 0 else -1 if s1 < 0 else 0
    need = max(0.0, s0, -s1) * rig.link.G
    omega = rig.speed_deg * RAD
    dt = rig.duration - rig.last
    p = np.asarray(models)
    inertia = rig.link.I * (1.0 + p[:, 19] if p.shape[1] == SIZE else 1.0) + p[:, 0]
    required = []
    for model in extend(p):
        lo, hi = end - rig.hold_deg * RAD, end + rig.hold_deg * RAD
        # Bound the eccentric gravity term by its Lipschitz constant.
        # The unilateral load is monotone in angle and speed for either side.
        mass = rig.link.G * (1.0 + model[19])
        d = abs(model[13]) * (hi - lo)
        lower = mass * s0 + disturbance(model, lo, -omega) - d
        upper = mass * s1 + disturbance(model, hi, omega) + d
        required.append(float(direction * (lower if direction > 0 else upper)))
    available = (
        p[:, 3] * (1 + p[:, 9])
        + p[:, 5]
        + (p[:, 4] + p[:, 12]) * omega
        + direction * p[:, 10]
        + 2 * inertia * omega / dt
    )
    # Models with loading friction proportional to motor torque can only
    # attain this favourable bound in the limit. Do not infer feasibility.
    delta = np.asarray(required) - available
    return {
        "direction": direction,
        "min_gravity_Nm": float(need),
        "duration_s": dt,
        "minimum_opposition_Nm": required,
        "opposing_capacity_upper_Nm": available.tolist(),
        "shortfall_Nm": np.maximum(delta, 0.0).tolist(),
        "excluded": int(np.sum(delta > 1e-8)),
        "worlds": len(p),
        "least_shortfall_Nm": float(max(0.0, min(delta))),
    }


def conflict(rig, models):
    """Exact-motion witness at the same angle. Combine time and world constraints.

    Acceleration, speed and gravity are prescribed at each instant. Motor and
    dry torques are allowed any values within their bounds. Even so, every
    memoryless passive assist must take a single value at a repeated angle.
    """
    q, v, acc = rig.profile()
    m = np.asarray(models)
    ideal = np.array([demand(p, rig.link.I, rig.link.G, q, v, acc) for p in m])
    radius = (m[:, 3] * (1 + m[:, 9]) + m[:, 5])[:, None]
    lower, upper = ideal - radius, ideal + radius
    times = rig.time
    # Use equality at evaluation precision. For the same knot angles and
    # reversed moves the quintic evaluates within floating point roundoff.
    report = None
    for angle in np.unique(np.round(q, 12)):
        ids = np.flatnonzero(np.round(q, 12) == angle)
        a, i = np.unravel_index(np.argmax(lower[:, ids]), (len(m), len(ids)))
        b, j = np.unravel_index(np.argmin(upper[:, ids]), (len(m), len(ids)))
        i, j = ids[i], ids[j]
        gap = float(lower[a, i] - upper[b, j])
        if gap > 1e-6 and (report is None or gap > report["gap_Nm"]):
            report = {
                "angle_deg": float(angle / RAD),
                "gap_Nm": gap,
                "min_assist": {"world": int(a), "time_s": float(times[i]), "Nm": float(lower[a, i])},
                "max_assist": {"world": int(b), "time_s": float(times[j]), "Nm": float(upper[b, j])},
            }
    return report
