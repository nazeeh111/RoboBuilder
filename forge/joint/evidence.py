"""Search rival explanations for the same first motion, then challenge extrapolation.

A fitted label is an effective response law. It cannot identify a damaged
component from position alone. Discovery and stress tests use no outcome table.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from forge.io import require

from .identify import Observation, bounds, fit
from .response import NAMES, demand, extend, response
from .task import RAD, STEP

LAWS = ("drive", "offset load", "unilateral resistance", "drive fade")
OFF = 13
EVENT = 14


@dataclass
class Explanations:
    models: np.ndarray
    laws: tuple[str, ...]
    errors: np.ndarray
    candidates: int
    fit_simulations: int
    plain: np.ndarray

    def summary(self):
        return {
            "hypotheses": [
                {
                    "model": law,
                    "mean_error_deg": round(float(e / RAD), 5),
                    "coefficients": dict(zip(NAMES, row.tolist(), strict=True)),
                }
                for law, e, row in zip(self.laws, self.errors, self.models, strict=True)
            ],
            "fit_simulations": int(self.fit_simulations),
            "candidates": int(self.candidates),
            "plain_best": dict(zip(NAMES[:13], self.plain[0].tolist(), strict=True)),
        }


def excursion(rig):
    a = rig.relative_motion[0][1]
    end = max((v for _, v in rig.relative_motion), key=lambda q: abs(q - a))
    return 1 if end >= a else -1


def models_for(rig, family):
    """Parameters are in SI. One additional load law at a time."""
    core = np.array(rig.motor)
    lo, hi = bounds(core)
    nominal = extend(core).ravel()
    a, b = extend(lo).ravel(), extend(hi).ravel()
    if family == 1:
        # Signed displacement and a small mass error.
        b[OFF] = min(rig.link.G * 0.24, core[3] * 0.26)
        a[OFF] = -b[OFF]
        a[19], b[19] = -0.15, 0.15
    elif family == 2:
        # A restoring load only beyond an unknown position.
        side = excursion(rig)
        travel = max(0.10, max(side * v * RAD for _, v in rig.relative_motion))
        v = side * np.array([0.04 * travel, 0.95 * travel])
        a[EVENT], b[EVENT] = v.min(), v.max()
        nominal[EVENT] = v.mean()
        b[15] = min(8.0, core[3] * 0.8 / max(0.22, travel * 0.45))
        b[16] = min(0.48, core[3] * 0.2)
    elif family == 3:
        b[17], b[18] = 0.42, 0.024
    return nominal, a, b


def predicted(engine, rig, models, z):
    return response(engine, rig, models, z.run, z.command, np.zeros(12), [0.0])


def errors(engine, rig, models, observations):
    cost = np.zeros(len(models))
    for z in observations:
        y = predicted(engine, rig, models, z)
        use = np.isfinite(z.position)
        diff = abs(y[:, use] - z.position[use])
        cost += np.nan_to_num(diff.mean(axis=1), nan=1e3)
    return cost / len(observations)


def explain(engine, rig, samples, *, seed=7, keep=8, structured=True):
    """Budgeted structural search. Families share only the ordinary servo fit.

    Retain explanations that fit the disclosed measurements and disagree
    in inverse effort. An excellent fit is not a guarantee after a change.
    """
    before = engine.runs
    require(
        1 <= len(samples) <= 3
        and 2 <= keep <= 16
        and all(
            isinstance(s, Observation)
            and s.link == rig.link
            and s.step == STEP
            and len(s.command) == len(rig.time)
            for s in samples
        ),
        "inconsistent calibration traces",
    )
    base = fit(engine, samples, rig.motor, seed=seed)
    if not structured:
        return Explanations(
            extend(base.models[:keep]),
            (LAWS[0],) * keep,
            base.fit_rad[:keep],
            base.draws,
            engine.runs - before,
            base.models,
        )
    rng = np.random.default_rng(seed + 91)
    noise = max(s.noise for s in samples)
    rows = [extend(base.models)]
    errors_all = [base.fit_rad]
    laws = [0] * len(base.models)
    total = base.draws
    # The three families are evaluated in one batch per round.
    nominal, lo, hi = [
        np.stack(x)[:, None, :] for x in zip(*(models_for(rig, j) for j in (1, 2, 3)), strict=True)
    ]
    delta = hi - lo

    def normalized(x):
        return np.divide(x - lo, delta, out=np.zeros_like(x - lo), where=delta > 0)

    ref = normalized(nominal)
    width = 32
    z = np.tile(rows[0], (3, 2, 1))
    z[:, 16:24, :] = nominal
    x = normalized(z)
    scale = normalized(nominal) * 0 + 1.0
    scale[..., :13] = 0.48
    x[:, :, 13:] = rng.random(x[:, :, 13:].shape)
    x += rng.normal(0.0, 0.035, x.shape) * scale
    elites = np.empty((3, 0, x.shape[2]))
    losses = np.empty((3, 0))
    truth = np.empty_like(losses)
    for i in range(12):
        if i:
            parent = rng.integers(len(elites[0]), size=(3, width))
            x = elites[np.arange(3)[:, None], parent]
            j, k = rng.integers(len(elites[0]), size=(2, 3, width))
            x += 0.70 * (elites[np.arange(3)[:, None], j] - elites[np.arange(3)[:, None], k])
            x[:, :7] = elites[:, :1]
            x += rng.normal(size=x.shape) * scale * (0.167 * (1.0 - i / 12) ** 2 + 0.027)
            # Probe weakly identified directions. Deliberately do not optimize
            # solely for parameter uniqueness inside a local basin.
            x[:, -5:] = elites[:, :1]
            axes = rng.integers(x.shape[-1], size=(3, 5))
            x[np.arange(3)[:, None], np.arange(-5, 0), axes] = rng.random((3, 5))
        x = np.clip(x, 0.0, 1.0) * (delta > 0)
        physical = lo + x * delta
        err = errors(engine, rig, physical.reshape(-1, len(NAMES)), samples).reshape(3, width)
        total += 3 * width
        penalty = (max(noise, 0.004) * 0.16) * np.sum((x - ref) ** 2, axis=-1)
        all_x = np.concatenate((elites, x), axis=1)
        all_loss = np.column_stack((losses, err + penalty))
        all_err = np.column_stack((truth, err))
        take = np.argsort(all_loss, axis=1, kind="stable")[:, :10]
        elites = all_x[np.arange(3)[:, None], take]
        losses = np.take_along_axis(all_loss, take, axis=1)
        truth = np.take_along_axis(all_err, take, axis=1)
    rows.extend(lo + elites * delta)
    errors_all.extend(truth)
    for i in range(1, 4):
        laws.extend([i] * len(elites[i - 1]))
    bank = np.vstack(rows)
    err = np.concatenate(errors_all)
    tag = np.array(laws)
    allowance = max(0.36 * RAD, 1.65 * noise, float(err.min()) * 0.36)
    possible = np.flatnonzero(err <= np.min(err) + allowance)
    ids = [int(np.argmin(err))]
    q, v, acc = rig.profile()
    use = np.rint(np.linspace(0, len(q) - 1, 18)).astype(int)
    signatures = []
    for model in bank:
        effort = demand(model, rig.link.I, rig.link.G, q[use], v[use], acc[use])
        cap = model[3] * (1.0 - 0.65 * model[17])
        signatures.append(
            np.r_[
                effort / cap,
                (model[5] + model[9] * cap) / cap,
                model[6] * 25,
                model[18] * 30,
                model[1] / rig.motor[1],
            ]
        )
    features = np.stack(signatures)
    # Include the best compatible explanation of each type. Then prioritize
    # disagreement about the requested motion, penalizing poor fits.
    for law in range(len(LAWS)):
        eligible = possible[tag[possible] == law]
        if eligible.size and law not in tag[ids] and len(ids) < keep:
            ids.append(int(eligible[np.argmin(err[eligible])]))
    while len(ids) < keep:
        distance = np.min(np.mean((features[possible, None, :] - features[ids]) ** 2, axis=-1), axis=1)
        weight = distance * np.exp(-(err[possible] - err.min()) / allowance)
        j = int(weight.argmax())
        if weight[j] < 1.0e-9:
            break
        ids.append(int(possible[j]))
    return Explanations(
        bank[ids], tuple(LAWS[tag[i]] for i in ids), err[ids], total, engine.runs - before, base.models
    )


def continuation(rig, models, before, observed):
    """Where can a one-sided load hide with no change to the first response?

    Put the onset strictly beyond both the predicted and measured support.
    A lift ending before the target need not have tested the rest of its path.
    """
    side = excursion(rig)
    last = rig.relative_motion[-1][1] * RAD
    end = last * side
    if end <= 0:
        return None
    reach = max(0.0, float(np.nanmax(side * observed)), float(np.max(side * before)))
    onset = reach + max(0.8 * RAD, 0.035 * (end - reach))
    if end - onset < 5 * RAD:
        return None
    eligible = np.flatnonzero((models[:, 15] == 0) & (models[:, 16] == 0))
    if not len(eligible):
        return None
    return side, onset, end, int(eligible[0])


def twins(models, cut, extra):
    """Convert torque at the requested hold into a one-sided stiffness."""
    side, onset, end, which = cut
    copies = np.repeat(models[which][None, :], len(extra), axis=0)
    copies[:, 14] = side * onset
    copies[:, 15] = np.asarray(extra) / (end - onset)
    return copies
