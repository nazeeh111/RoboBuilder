"""Generate a second design *from* a failed decision, without buying another observation.

Find pairs whose combined torque curve fits the feasible interval. Generate
a common waveform against representative counterexamples, then challenge
the finalists on the full stress set. The budget is for new design trials.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from forge.io import require

from .challenge import Review, scenarios
from .design import evaluate, generate, improve, solve
from .dynamics import moments
from .evidence import explain
from .hardware import pair_clearance, search_space
from .response import demand

BUDGET = 3072


def atlas(rig, models, rng):
    """Fit a torque corridor at 41 points. Search pairs by residual similarity.

    Each candidate's torque subtracts the acceleration and gravitational
    demand of its moving fastener. Pair by dot products before running any
    trajectory. A distance shortlist is only a proposal generator.
    """
    eyes = search_space(rig, rng, 32768)
    if not eyes:
        return [()], 0
    use = np.unique(np.rint(np.linspace(0, len(rig.time) - 1, 41)).astype(int))
    q, v, acc = [a[use] for a in rig.profile()]
    field = np.array([e.rod(rig.stock) for e in eyes])
    moving = np.array([rig.eye_kg(e) for e in eyes])[:, None]
    radius = -field[:, 3:4]
    tau = moments(field[:, None, :], q)[0] - moving * radius * (radius * acc + 9.81 * np.sin(q))
    need = np.array([demand(p, rig.link.I, rig.link.G, q, v, acc) + p[5] * np.tanh(12 * v) for p in models])
    cap = (models[:, 3] * (1.0 - models[:, 17]) * (1.0 - models[:, 9]))[:, None]
    lo = (need - cap).max(0)
    hi = (need + cap).min(0)
    mid = 0.5 * (hi + lo)
    weights = 1.0 / np.maximum(0.28 * np.median(cap), (hi - lo) * 0.5)
    weights /= np.max(weights)
    weights[rig.time[use] >= rig.last] *= 1.18

    def quality(tau):
        x = abs(tau - mid) * weights
        return x.max(axis=1) + 0.38 * np.sqrt((x**2).mean(axis=1))

    def diverse(options, scores, count):
        keep = []
        fingerprints = set()
        for i in np.argsort(scores, kind="stable"):
            pair = options[i]
            key = tuple((e.code, e.x // 13, e.y // 13, e.radius // 10) for e in pair)
            if key in fingerprints:
                continue
            keep.append(pair)
            fingerprints.add(key)
            if len(keep) == count:
                break
        return keep

    available = [(e,) for e in eyes]
    top = diverse(available, quality(tau), 14)
    if rig.kits < 2 or rig.depth_mm < 37:
        return [(), *top], len(eyes)
    part = np.array([rig.price([e]) for e in eyes])
    inside = np.array([not e.raised for e in eyes])
    if not inside.any():
        return [(), *top], len(eyes)
    # Select diverse inner springs including weak and opposing ones.
    ids = np.flatnonzero(inside)
    half = quality(2.0 * tau[ids])
    ids = np.unique(np.r_[ids[np.argsort(half)[:72]], rng.choice(ids, min(96, len(ids)), replace=False)])
    # 168 x N pair distances using samples of the required residual.
    curves = tau * weights
    query = mid * weights - curves[ids]
    cost = (curves * curves).sum(axis=1)[None, :] - 2 * (query @ curves.T)
    code = np.array([e.code for e in eyes])
    limited = np.array([rig.stock[e.code].count < 2 for e in eyes])
    valid = (part[ids, None] + part <= rig.max_cost) & (~limited | (code[ids, None] != code[None, :]))
    valid &= abs(radius[ids] - radius.T) >= 0.010
    cost = np.where(valid, cost, np.inf)
    n = min(len(eyes), 24)
    pick = np.argpartition(cost, n - 1, axis=1)[:, :n]
    rows, cols = np.nonzero(np.take_along_axis(valid, pick, axis=1))
    if not len(rows):
        return [(), *top], len(eyes)
    a, b = ids[rows], pick[rows, cols]
    ranks = quality(tau[a] + tau[b])
    order = np.argsort(ranks, kind="stable")[:640]
    pool = [(eyes[a[i]], eyes[b[i]]) for i in order]
    feasible = pair_clearance(pool, *rig.envelope) >= 0
    winners = diverse([v for v, ok in zip(pool, feasible, strict=True) if ok], ranks[order][feasible], 14)
    return [(), *top, *winners], len(eyes) + int(valid.sum())


def representative(rig, models):
    """Farthest-first points in required torque, delay and gain, including the hardest hold."""
    q, v, a = (x[::10] for x in rig.profile())
    shape = np.stack([demand(m, rig.link.I, rig.link.G, q, v, a) / m[3] for m in models])
    vectors = np.column_stack(
        [shape, models[:, 6] * 65, models[:, 1] * 2 / rig.motor[1], models[:, 17] * 4, models[:, 18] * 100]
    )
    ids = [int(np.argmax(np.max(abs(shape), axis=1)))]
    dist = np.full(len(vectors), np.inf)
    while len(ids) < min(len(models), 12):
        dist = np.minimum(dist, np.sum((vectors - vectors[ids[-1]]) ** 2, axis=1))
        dist[ids] = -1.0
        ids.append(int(np.argmax(dist)))
    return ids


def seek(s, models, method):
    r = s.rig
    rng = np.random.default_rng(8123)
    ids = representative(r, models)
    pool = models[ids]
    if method == "repeat":
        result = solve(
            r,
            pool,
            installed=s.proposal.programs[0],
            budget=BUDGET,
            worlds=len(pool),
            engine=s.engine,
            seed=8123,
        )
        return result.programs, result.ratios.max(axis=(1, 2)), result.report["generated"]
    require(method == "atlas", "unknown method")
    layouts, n = atlas(r, models, rng)
    count = BUDGET // len(pool)
    seeds = count * 2 // 3
    plans = generate(r, pool, layouts, seeds + 1, rng, r.readback)
    # Keep a range of gains. Avoid exciting delayed drives by pairing high
    # stiffness with new timing corrections at a lower bandwidth.
    scores = []
    curves = []
    while True:
        new = plans[len(scores) :]
        _, q, _, ratios = evaluate(s.engine, r, pool, new)
        scores.extend(ratios.max(axis=(1, 2)))
        curves.extend(q)
        if len(plans) >= count:
            break
        take = min(count - len(plans), 32)
        which = np.argsort(scores, kind="stable")[np.arange(take) // 4]
        plans.extend(improve(r, [plans[i] for i in which], np.stack([curves[i] for i in which]), rng))
    return plans, np.array(scores), n


def revise(session, first, *, fits=None, method="atlas"):
    if (
        not session.rig.contact
        or session.issue
        or first.decision.action != "stop"
        or not first.decision.active
    ):
        return first
    s = session
    r = s.rig
    ask = first.decision.inquiry or {}
    fits = fits or explain(s.engine, r, [s.z])
    models, tests = scenarios(fits, r, ask.get("answer"))
    start = s.engine.runs
    plans, scores, n = seek(s, models, method)
    possible = np.flatnonzero(scores <= 1.0)
    stats = dict(
        first.report,
        count=len(models),
        fits=len({t["fit"] for t in tests}),
        refinement=method,
        combinations=n,
        additional_programs=len(plans),
        additional_runs=s.engine.runs - start,
    )
    # Attempt the best member of each cost tier first. Keep the verification
    # ceiling the same for the independent random-restart comparator.
    order = sorted(possible, key=lambda j: (len(plans[j].eyes), r.price(plans[j].eyes), scores[j]))
    verified = 0
    for i in order[:8]:
        p = plans[i]
        if r.price(p.eyes) > r.contact.miss:
            continue
        _, q, e, ratios = evaluate(s.engine, r, models, [p], refine=2)
        verified += len(models)
        if np.max(ratios) <= 1.0 and np.isfinite(q).all():
            p.verify(r)
            stats.update(verification=verified, new_worst=float(ratios.max()))
            j = len(s.proposal.programs)
            # Add only the selected, verified command. Never change the set
            # of alternatives used for pricing or scoring the original plan.
            s.proposal.programs = [*s.proposal.programs, p]
            d = replace(
                first.decision,
                action="rebuild" if p.eyes else "program",
                chosen=j,
                cost=r.price(p.eyes) + ask.get("cost", 0.0),
                refusal="",
            )
            return Review(d, models, tests, stats, (q[0], e[0], ratios[0]))
    stats["verification"] = verified
    return Review(first.decision, models, tests, stats, None)
