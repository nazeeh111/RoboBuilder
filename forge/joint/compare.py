"""Counterfactual servo responses and measurement value. No archive or evaluator imports."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from forge.io import require

from .identify import fit, propagation


@dataclass(frozen=True)
class Forecast:
    response: np.ndarray
    losses: np.ndarray
    spread: np.ndarray


def risk_table(y, command):
    losses = np.mean(np.abs(y - command), axis=-1)
    require(np.isfinite(losses).all(), "unstable predicted motion")
    return losses


def group(y, reference):
    # Models by actions by time.
    median = np.median(y, axis=0)
    losses = risk_table(y, reference)
    spread = np.mean(np.abs(y - median), axis=(0, 2))
    return Forecast(median, losses, spread)


def plan_query(losses, view, noise, *, prices, stop):
    """One-step value of information under a finite ambiguity set.

    A view's rows are predictions of a measurement in each possible world.
    Compare the cheapest decision before and after a noisy reading. The loss
    matrix may include abstention. No true outcome appears here.
    """
    loss = np.array(losses, float)
    require(loss.ndim == 2 and np.isfinite(loss).all() and min(loss.shape) > 0, "invalid outcomes")
    require(
        noise > 0 and set(view) == set(prices) and all(x >= 0 for x in prices.values()), "unknown probe cost"
    )
    if stop is not None:
        loss = np.column_stack([loss, np.full(len(loss), stop)])
    initial = float(np.min(np.mean(loss, axis=0)))
    comparisons = {}
    for key, x in view.items():
        a = np.atleast_2d(x).astype(float)
        require(len(a) == len(loss) and np.isfinite(a).all(), "invalid probe")
        d2 = np.mean((a[:, None, :] - a[None, :, :]) ** 2, axis=-1)
        # Row-stochastic noise channel. A virtual reply is quantized to a
        # representative trajectory, allowing equal replies to remain ambiguous.
        likelihood = np.exp(-0.5 * d2 / (noise**2))
        likelihood /= likelihood.sum(axis=1, keepdims=True)
        post = float(np.sum(np.min(likelihood.T @ loss, axis=1)) / len(loss))
        value = initial - post
        comparisons[key] = {
            "prior": initial,
            "conditional": post,
            "cost": prices[key],
            "gain": value,
            "net": value - prices[key],
            "rms_spread": float(np.sqrt(np.mean(d2))),
        }
    best = max(comparisons, key=lambda k: comparisons[k]["net"], default=None)
    return (best if best is not None and comparisons[best]["net"] > 1e-12 else None), comparisons


def update(models, actual, noise):
    """Weight the *existing* explanations. Unexpected measurements trigger refusal."""
    valid = np.isfinite(actual)
    require(valid.mean() >= 0.6 and models.shape[1] == len(actual), "insufficient measurement")
    dist = np.mean((models[:, valid] - actual[valid]) ** 2, axis=1)
    if np.min(dist) > (4 * noise) ** 2:
        return None
    weight = np.exp(-0.5 * (dist - dist.min()) / noise**2)
    return weight / weight.sum()


def choices(engine, observation, stock, target, gains, *, samples=16, width=48, rounds=13):
    """Starting angle and command are taken only from the allowed observation."""
    require(len(gains) > 0 and all(a > 0 and b >= 0 for a, b in gains), "no position-control interventions")
    z = observation
    u, q = z.command, z.position
    require(np.all(np.isfinite(q)), "use a complete trace for residual comparison")
    result = fit(engine, [z], stock, width=width, rounds=rounds, size=samples)
    simple = fit(engine, [z], stock, simple=True, width=width, rounds=rounds, size=samples)
    point = result.models
    original = engine.simulate(point, z.run, u, z.step)
    forecasts = {}
    worlds = []
    for gain in gains:
        body = target.run(*gain, float(q[0]))
        response = engine.simulate(np.vstack([stock, simple.models[0], point]), body, u, z.step)
        adjustment = propagation(z, original, response[2:], point, gain)
        worlds.append(adjustment)
        for k, trace in {
            "ideal": u,
            "unchanged": q,
            "scaled": u + (q - u) * z.gains[0] / gain[0],
            "nominal": response[0],
            "coulomb": response[1],
            "single": response[2],
            "ensemble": np.median(response[2:], axis=0),
            "transport": np.median(adjustment, axis=0),
        }.items():
            forecasts.setdefault(k, []).append(trace)
    dist = group(np.stack(worlds, axis=1), u)
    return {k: np.stack(v) for k, v in forecasts.items()}, dist, result
