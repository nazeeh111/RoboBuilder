"""Bounded identification of effective joint models from command and angle.

Fitted values describe a response. The acceptable set is not a posterior
over camera errors, construction defects or causes of a physical failure.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from forge.io import require

from .dynamics import PARAMETERS, Link, N


@dataclass(frozen=True)
class Observation:
    link: Link
    gains: tuple[float, float]
    command: np.ndarray
    position: np.ndarray
    step: float
    noise: float = 0.004

    def __post_init__(self):
        require(1e-4 <= self.step <= 0.1 and 0 <= self.noise <= 0.3, "invalid clock or resolution")
        require(len(self.gains) == 2 and self.gains[0] > 0 and self.gains[1] >= 0, "invalid position gain")
        a, b = self.command, self.position
        require(
            a.ndim == 1 and a.shape == b.shape and 12 <= len(a) <= 10000 and len(a) * self.step <= 30.0,
            "need 12 or more uniformly timed samples, up to 30 s",
        )
        require(np.isfinite(a).all() and max(abs(a)) <= 8 and not np.isinf(b).any(), "invalid angles")
        require(
            np.isfinite(b[0]) and np.isfinite(b).mean() >= 0.65 and np.nanmax(abs(b)) <= 8,
            "need an initial angle and at least 65% measured positions",
        )

    @property
    def run(self):
        return self.link.run(*self.gains, float(self.position[0]))


# Rotor inertia, proportional and derivative scales, torque ceiling, viscous
# and dry drag, input delay, velocity filter, dead band, load drag, bias, zero
# and back EMF. These are starting assumptions, not pre-calibrated models.
STOCK = {
    "voltage": [0.0003, 0.042, 2.1e-5, 0.73, 0.004, 0.021, 0.004, 0.003, 0.001745, 0.07, 0.0, 0.0, 0.035],
    "serial": [0.006, 0.58, 0.0, 3.75, 0.075, 0.12, 0.006, 0.0, 0.01, 0.08, 0.0, 0.0, 0.19],
    "current": [0.0008, 0.97, 1.0, 1.0, 0.009, 0.035, 0.001, 0.015, 0.0, 0.36, 0.0, 0.0, 0.0],
    "example": [0.0011, 1.0, 1.0, 1.25, 0.044, 0.038, 0.011, 0.006, 0.002, 0.04, 0.0, 0.0, 0.028],
}


def bounds(center, simple=False):
    center = np.asarray(center, float)
    require(
        center.shape == (N,)
        and np.isfinite(center).all()
        and min(center[:10]) >= 0
        and min(center[0], center[1], center[3]) > 0
        and center[12] >= 0,
        "check motor parameters",
    )
    low = center * np.array([0.32, 0.52, 0.33, 0.55, 0.18, 0.15, 0.12, 0.2, 0.45, 0.1, 0, 0, 0.5])
    high = center * np.array([3.0, 1.85, 2.1, 1.55, 4.0, 2.7, 2.8, 2.1, 1.6, 1.85, 0, 0, 1.65])
    high[6] = max(high[6], 0.006)
    high[9] = min(high[9], 0.82)
    high[11] = 0.022
    low[11] = -0.022
    # Do not infer an external torque offset and a sensor zero simultaneously.
    high[10] = low[10] = center[10]
    if simple:
        low[[7, 8, 9, 11]] = high[[7, 8, 9, 11]] = 0
    return low, high


@dataclass
class Ensemble:
    models: np.ndarray
    fit_rad: np.ndarray
    nominal: np.ndarray
    draws: int

    def diagnostics(self):
        return {
            "best_mae_deg": float(np.rad2deg(self.fit_rad.min())),
            "accepted_mae_deg": np.rad2deg(self.fit_rad).tolist(),
            "span": {
                p: [float(v.min()), float(v.max())] for p, v in zip(PARAMETERS, self.models.T, strict=True)
            },
            "fits": len(self.models),
            "candidates": self.draws,
        }


def discrepancy(engine, models, samples):
    total = np.zeros(len(models))
    for z in samples:
        y = engine.simulate(models, z.run, z.command, z.step)
        visible = np.isfinite(z.position)
        errors = y[:, visible] - z.position[visible]
        total += np.nan_to_num(np.mean(np.abs(errors), axis=1), nan=1000.0)
    return total / len(samples)


def fit(engine, samples, nominal, *, seed=7, simple=False, size=16, width=48, rounds=13, prior=0.004):
    """Stratified initial points, elite covariance search, then diverse feasible points.

    Fixed simulation budget per observation. Only the measured channels are
    used. Parameter diversity breaks ties so the best-fit basin cannot
    silently erase weakly constrained alternatives.
    """
    require(
        1 <= len(samples) <= 4 and 2 <= size <= width and width >= 16 and rounds >= 2, "invalid fit budget"
    )
    rng = np.random.default_rng(seed)
    mid = np.array(nominal, dtype=float)
    lower, upper = bounds(mid, simple)
    span = upper - lower
    active = span > 0.0
    ref = np.clip(np.divide(mid - lower, span, out=np.zeros(N), where=active), 0, 1)
    prior_scale = max(prior, np.mean([s.noise for s in samples]))
    X = np.empty((0, N))
    loss = np.array([])
    fit_loss = np.array([])
    elite = max(8, width // 4)
    for it in range(rounds):
        if it == 0:
            x = np.stack([(rng.permutation(width) + rng.random(width)) / width for _ in range(N)], axis=1)
            x[: width // 3] = ref + rng.normal(size=(width // 3, N)) * 0.1
            x[0] = ref
        else:
            parents = X[:elite]
            scale = 0.022 + 0.12 * (1 - it / rounds) ** 2
            x = parents[rng.integers(elite, size=width)].copy()
            # Differential steps preserve the elongated valleys caused by scale ambiguity.
            ij = rng.integers(elite, size=(width, 2))
            x += 0.62 * (parents[ij[:, 0]] - parents[ij[:, 1]])
            x += rng.normal(size=x.shape) * scale
            n = width // 3
            x[:n] = parents[0] + rng.normal(size=(n, N)) * scale
            # Include exact one-coordinate sweeps, also in poorly constrained directions.
            idx = np.where(active)[0]
            h = min(len(idx), width // 3)
            x[-h:] = parents[0]
            x[np.arange(width - h, width), idx[:h]] = rng.random(h)
        x = np.clip(x, 0, 1) * active
        y = discrepancy(engine, lower + x * span, samples)
        scores = y + prior_scale * np.mean(((x - ref)[:, active]) ** 2, axis=1) * 3
        X = np.vstack([X, x])
        fit_loss = np.r_[fit_loss, y]
        loss = np.r_[loss, scores]
        ix = np.argsort(loss, kind="stable")
        X, loss, fit_loss = X[ix], loss[ix], fit_loss[ix]
    require(fit_loss[0] < 10, "no stable fit")
    tol = max(0.004, fit_loss[0] * 0.3, prior_scale * 1.5)
    limit = max(size, int(np.sum(loss <= loss[0] + tol)))
    cloud = X[:limit]
    prior_weight = np.exp(-np.minimum(5, (loss[:limit] - loss[0]) / tol))
    chosen = [0]
    distances = np.full(limit, np.inf)
    for i in range(1, size):
        distances = np.minimum(distances, np.sum((cloud - cloud[chosen[-1]]) ** 2, axis=1))
        distances[chosen] = -1.0
        chosen.append(int(np.argmax(prior_weight * distances)))
    return Ensemble(lower + X[chosen] * span, fit_loss[chosen], mid, width * rounds)


def propagation(first, baseline, future, models, new):
    """Linearized disturbance transport through the new closed loop.

    For the same imposed trajectory and load, residual torque from an
    earlier run induces H_new/H_old times its angular deviation. Solve for
    the difference in the two errors, avoiding second derivatives of video.
    Approximate the local slope of saturated motors conservatively.
    """
    dt = first.step
    base = first.position
    correction = base[None, :] - baseline
    if np.isnan(correction).any():
        valid = np.flatnonzero(np.isfinite(base))
        correction = np.interp(np.arange(len(base)), valid, base[valid])[None, :] - baseline
    # Zero-order transfer is identifiable even for a quasi-static trace.
    old = first.gains
    r = old[0] / new[0]
    f = np.fft.rfftfreq(len(base), d=dt) * 2 * np.pi
    i = complex(0, 1)
    k1 = models[:, 1, None] * old[0]
    k2 = models[:, 1, None] * new[0]
    stiffness = max(0.0, first.link.G * float(np.mean(np.cos(first.command))))
    # A smoothed linear residual term. Suppress unresolved high-frequency content.
    inertia = first.link.I + models[:, 0, None]
    d0 = np.maximum(models[:, 4, None] + models[:, 12, None], 0.55 * np.sqrt(inertia * k2))
    den = k2 + stiffness - inertia * f**2 + i * f * (d0 + models[:, 2, None] * new[1])
    num = k1 + stiffness - inertia * f**2 + i * f * (d0 + models[:, 2, None] * old[1])
    h = (0.5 * r + 0.5 * num / den) / (1 + (f / 50.0) ** 4)
    filtered = np.fft.irfft(np.fft.rfft(correction, axis=1) * h, n=len(base))
    return future + filtered
