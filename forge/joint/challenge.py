"""Try to falsify a proposed build with alternative drives and indistinguishable workpieces.

The fast search uses a small representative set. The release check expands
every retained free-stroke drive against reading-conditioned boundaries,
then looks for one program that survives *the same* cases simultaneously.
A finite stress test, not a continuous-domain certificate.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, replace

import numpy as np

from forge.io import require

from .design import evaluate
from .evidence import explain
from .task import RAD

LABELS = ("mean error", "peak error", "hold error", "settling speed", "travel")


def compatible(c, target, reading):
    """Enumerate endpoints, clipped gauge intersections and interior points.

    k is effective angular stiffness, a the contact angle and b the product
    k*a. At angle x the resisting torque is max(0,k*x-b). A gauge interval
    is a strip or half-plane in (k,b). Map back to physical coordinates.
    """
    start, finish = map(abs, c.onset)
    goal = abs(target)
    if reading:
        x = abs(reading["angle_deg"])
        lower = max(0.0, reading["Nm"] - c.precision)
        upper = reading["Nm"] + c.precision
        if upper < 0.0:
            return []
    else:
        x, lower, upper = goal, 0.0, c.rated
    knots = {start, finish}
    for y in (lower, upper):
        if y < c.rated:
            at = (c.rated * x - y * goal) / (c.rated - y)
            if start < at < finish:
                knots.add(at)
    if start < x < finish:
        knots.add(x)
    ordered = sorted(knots)
    knots.update(np.linspace(start, finish, 5))
    knots.update((a + b) / 2 for a, b in itertools.pairwise(ordered))
    resist = []
    for at in sorted(knots):
        fraction = max(0.0, (x - at) / (goal - at))
        if fraction < 1e-12:
            if lower > 1e-10:
                continue
            lo, hi = 0.0, c.rated
        else:
            lo, hi = lower / fraction, min(c.rated, upper / fraction)
            if lo > hi + 1.0e-9:
                continue
            lo = min(hi, lo)
        for torque in np.linspace(lo, hi, 3 if reading else 5):
            resist.append((float(np.sign(target) * at), float(torque)))
    return list(dict.fromkeys(resist))


@dataclass
class Review:
    decision: object
    models: np.ndarray
    tests: list
    report: dict
    curves: tuple | None


def scenarios(bank, rig, answer):
    ids = np.flatnonzero((bank.models[:, 15:17] == 0).all(axis=1))
    goal = rig.relative_motion[-1][1]
    rows = []
    tests = []
    for i in ids:
        for angle, torque in compatible(rig.contact, goal, answer):
            model = bank.models[i].copy()
            model[14] = angle * RAD
            model[15] = torque / (abs(goal - angle) * RAD)
            rows.append(model)
            tests.append({"fit": int(i), "response": bank.laws[i], "contact_deg": angle, "Nm": torque})
    require(len(rows) > 0, "no drive or workpiece fits this reading")
    return np.stack(rows), tests


def check(session, decision, *, fits=None):
    from .session import audit

    rig = session.rig
    p = session.proposal
    engine = session.engine
    empty = Review(decision, np.empty((0, 20)), [], {}, None)
    if decision.chosen is None:
        return empty
    if not rig.contact:
        d, curves = audit(engine, rig, session.bank, p, decision)
        return Review(d, session.bank.models[list(d.active)], [], {}, curves)
    fits = fits or explain(engine, rig, [session.z])
    answer = (decision.inquiry or {}).get("answer")
    models, tests = scenarios(fits, rig, answer)
    programs = p.programs
    take = decision.chosen
    ids = np.flatnonzero((p.ratios[:, list(decision.active)] <= 1.0).all(axis=(1, 2)))
    # Require the original coarse checks as well. Preserve its chosen plan
    # if it survives. Search other filed actions only on counterexample.
    ids = sorted(map(int, ids), key=lambda i: (len(programs[i].eyes), rig.price(programs[i].eyes), i))
    require(take in ids, "initial choice not screened")
    info = {
        "count": len(models),
        "fits": len({t["fit"] for t in tests}),
        "original": take,
        "screened": 0,
        "simulations": 0,
    }

    def test(index, which, refine=2):
        info["simulations"] += len(which) * len(index)
        _, q, e, r = evaluate(engine, rig, models[which], [programs[i] for i in index], refine=refine)
        return q, e, r

    def assess(i):
        y, e, r = test([i], np.arange(len(models)))
        info["screened"] += 1
        if not np.isfinite(y).all():
            return 1.0e6, None, {"failure": "unstable integration"}
        k, l = np.unravel_index(np.argmax(r[0]), r[0].shape)
        return (
            float(r[0, k, l]),
            (y[0], e[0], r[0]),
            dict(tests[k], index=int(k), criterion=LABELS[l], ratio=float(r[0, k, l])),
        )

    worst, curves, witness = assess(take)
    info["initial_worst"] = witness
    if worst > 1.0:
        info["rejected"] = take
        current = None
        # First try the witness on every alternative. A single violation
        # suffices to discard a proposal. No tuning or new motor files.
        options = [i for i in ids if i != take]
        if options:
            _, _, ratios = test(options, [witness.get("index", 0)])
            info["screened"] += len(options)
            survivors = [i for i, r in zip(options, ratios, strict=True) if r.max() <= 1.0]
            for i in survivors:
                pr = programs[i]
                price = rig.price(pr.eyes)
                if price > rig.contact.miss:
                    continue
                if current and current[:2] < (len(pr.eyes), price):
                    break
                value, result, hit = assess(i)
                key = (len(pr.eyes), price, value, i)
                if value <= 1.0 and (current is None or key < current):
                    current = key
                    take, curves, witness = i, result, hit
        if current is None:
            stop = replace(
                decision,
                chosen=None,
                action="stop",
                cost=(decision.inquiry or {}).get("cost", 0.0),
                refusal="A compatible load defeated the selected change. No filed alternative passed the expanded check.",
            )
            return Review(stop, models, tests, info, None)
    pr = programs[take]
    pr.verify(rig)
    info.update(selected=take, final_worst=witness)
    d = replace(
        decision,
        chosen=take,
        action="keep" if take == 0 else "rebuild" if pr.eyes else "program",
        cost=float(rig.price(pr.eyes) + (decision.inquiry or {}).get("cost", 0.0)),
    )
    return Review(d, models, tests, info, curves)
