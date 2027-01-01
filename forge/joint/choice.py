"""Choose one change or price a single measurement by the changes it enables.

The search sees only motion and the user's drawing. Costs and measurement
error belong to the task. A workpiece reading concerns just that workpiece
on a separate fixture. This module doesn't move anything.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

import numpy as np

from forge.io import require

from .design import Program, Proposal, saturate
from .evidence import Explanations, predicted
from .identify import Observation
from .task import RAD, STEP


def envelope(rig, bank: Explanations, observation):
    """Cross alternate drive explanations with discretized resistance curves.

    A passive workpiece can be absent or spring loaded. The *user* supplies
    the torque bound and the possible engagement interval. Do not use a
    fitted second resistance as another copy of the same workpiece.
    """
    c = rig.contact
    if c is None:
        return bank
    side = np.sign(rig.relative_motion[-1][1])
    require(
        np.nanmax(observation.position * side) / RAD < abs(c.onset[0]),
        "motion already reached the workpiece. Use a free stroke calibration or remove the workpiece assumption",
    )
    candidates = np.flatnonzero((bank.models[:, 15:17] == 0).all(axis=1))
    require(len(candidates), "a free-stroke fit is missing. Check the workpiece and calibration")
    # Keep distinct drive families. Include two representatives at all
    # resistance levels, avoiding correlation between a reading and the drive.
    ids = [candidates[0]]
    if len(candidates) > 1:
        i = next((j for j in candidates[1:] if bank.laws[j] != bank.laws[ids[0]]), candidates[1])
        ids.append(i)
    names, models, errs = [], [], []
    for level in range(4):
        for onset in c.onset if level and c.onset[0] != c.onset[1] else c.onset[:1]:
            torque = c.rated * level / 3.0
            for j in ids:
                p = bank.models[j].copy()
                p[14] = onset * RAD
                p[15] = torque / (abs(rig.relative_motion[-1][1] - onset) * RAD)
                names.append(bank.laws[j])
                models.append(p)
                errs.append(bank.errors[j])
    return Explanations(
        np.array(models), tuple(names), np.array(errs), bank.candidates, bank.fit_simulations, bank.plain
    )


@dataclass
class Decision:
    action: str
    chosen: int | None
    active: tuple[int, ...]
    cost: float
    inquiry: dict | None = None
    refusal: str = ""

    def program(self, proposal):
        return proposal.programs[self.chosen] if self.chosen is not None else None


def decide(rig, proposal: Proposal):
    """Select the least invasive hard pass for each compatible subset."""
    limits = proposal.ratios.max(axis=-1)
    prices = np.array([rig.price(p.eyes) for p in proposal.programs])
    effort = np.array([len(p.eyes) for p in proposal.programs])
    miss = rig.contact.miss if rig.contact else max(1.0, rig.max_cost + 1.0)

    @cache
    def select(ids):
        require(ids, "no surviving explanations")
        passed = np.flatnonzero((limits[:, list(ids)] <= 1).all(axis=1))
        if len(passed) == 0:
            return Decision(
                "stop",
                None,
                ids,
                miss,
                refusal="No generated change met every tolerance across the remaining models.",
            )
        if passed[0] == 0:
            return Decision("keep", 0, ids, 0.0)

        def key(j):
            return (effort[j], prices[j], float(limits[j, list(ids)].max()), proposal.objectives[j], j)

        i = int(min(passed, key=key))
        if prices[i] > miss:
            return Decision(
                "stop",
                None,
                ids,
                miss,
                refusal="The least invasive passing change costs more than the stated cost of stopping.",
            )
        return Decision("program" if not effort[i] else "rebuild", i, ids, float(prices[i]))

    return select


def gauges(rig, models):
    c = rig.contact
    target = rig.relative_motion[-1][1]
    # Each quote is for the workpiece alone. The relative costs are a
    # fixed setup half and a travel-dependent half.
    onset = models[:, 14] / RAD
    for portion in (0.25, 0.5, 0.75, 1.0):
        angle = c.onset[0] + portion * (target - c.onset[0])
        part = np.clip((angle - onset) / (target - onset), 0.0, 1.0)
        reading = part * models[:, 15] * abs(target - onset) * RAD
        # Each support point represents a cell. Retain sensors within the
        # measurement tolerance plus half a discretization cell, including
        # the possible change of onset across the interval.
        extremes = np.clip((angle - np.array(c.onset)) / (target - np.array(c.onset)), 0.0, 1.0)
        middle = (c.onset[0] + c.onset[1]) / 2
        midpoint = np.clip((angle - middle) / (target - middle), 0.0, 1.0)
        t = models[:, 15] * abs(target - onset) * RAD
        left = part.copy()
        right = part.copy()
        # Zero torque has no onset information.
        left = np.where(t == 0, min(extremes), np.minimum(left, midpoint))
        right = np.where(t == 0, max(extremes), np.maximum(right, midpoint))
        low = np.maximum(0.0, t - c.rated / 6) * left - c.precision
        high = np.minimum(c.rated, t + c.rated / 6) * right + c.precision
        yield float(angle), c.price * (0.5 + 0.5 * portion), reading, low, high


def meter(rig, bank, proposal, *, answer=None, mode="value"):
    """Choose the best expected reduction in the user's cost under a finite prior.

    The same plans have already been scored for every potential reply.
    No post-measurement optimization or change of budget is possible.
    """
    require(
        rig.contact is not None and mode in {"never", "full", "first", "spread", "value"},
        "invalid workpiece mode",
    )
    c = rig.contact
    select = decide(rig, proposal)
    base = select(tuple(range(len(bank.models))))
    if mode == "never":
        require(answer is None, "unexpected measurement")
        return base
    views = {}
    for angle, cost, signals, lo, hi in gauges(rig, bank.models):

        def read(value, lo=lo, hi=hi):
            return tuple(np.flatnonzero((lo <= value + 1e-10) & (hi >= value - 1e-10)).tolist())

        # Uniform on supported torque levels, then onset endpoints.
        # Exact, high and low readings receive equal weight.
        # Acquire the distribution implied by the enumerated hypotheses.
        # Repetition of the zero level keeps it as likely as each nonzero level.
        values = np.r_[signals, np.zeros(len(signals) // 7)] if len(signals) % 7 == 0 else signals
        cases = [read(x + err) for x in values for err in (-c.precision, 0.0, c.precision)]
        loss = float(np.mean([select(s).cost if s else c.miss for s in cases]))
        views[angle] = (
            read,
            {
                "angle_deg": round(angle, 8),
                "cost": float(cost),
                "range_Nm": [float(lo.min()), float(hi.max())],
                "spread_Nm": float(np.std(signals)),
                "expected_cost": loss + cost,
                "net_saving": base.cost - loss - cost,
            },
        )
    best = max(views, key=lambda k: (views[k][1]["net_saving"], -views[k][1]["cost"]))
    if mode == "value" and views[best][1]["net_saving"] < 1.0e-8:
        require(answer is None, "no measurement was requested")
        base.inquiry = {
            "requested": False,
            "unmeasured_cost": base.cost,
            "options": [v for _, v in views.values()],
        }
        return base
    if mode == "full":
        best = list(views)[-1]
    if mode == "first":
        best = next(iter(views))
    if mode == "spread":
        best = max(views, key=lambda k: views[k][1]["spread_Nm"])
    compatible, quote = views[best]
    request = {
        "requested": True,
        "kind": "workpiece",
        "unmeasured_cost": base.cost,
        "read_deg": quote["angle_deg"],
        "cost": quote["cost"],
        "precision_Nm": c.precision,
        "options": [v for _, v in views.values()],
    }
    if answer is None:
        return Decision("measure", None, base.active, quote["cost"], request)
    require(
        type(answer) is dict
        and set(answer) == {"angle_deg", "Nm"}
        and all(type(x) in (int, float) and np.isfinite(x) for x in answer.values())
        and abs(answer["angle_deg"] - best) <= 1e-6,
        "reply must specify the requested angle_deg and Nm",
    )
    request["answer"] = answer
    subset = compatible(answer["Nm"])
    if not subset:
        return Decision(
            "stop",
            None,
            (),
            quote["cost"] + c.miss,
            request,
            "The workpiece reading contradicts every proposed response. Recheck the units, bound and engagement range.",
        )
    d = select(subset)
    d.inquiry = request
    d.cost += quote["cost"]
    return d


def probe_library(rig):
    """Brief free-stroke references. Never send a command to an instrument."""
    x = rig.time / rig.duration
    q0 = rig.relative_motion[0][1] * RAD
    span = max((v * RAD - q0 for _, v in rig.relative_motion), key=abs)
    amp = min(abs(span), 28 * RAD) * np.sign(span)
    for index, cycles in enumerate((1, 2, 3)):
        u = q0 + amp * 0.5 * (1.0 - np.cos(2 * np.pi * cycles * x))
        yield ("slow", "double", "triple")[index], Program((), rig.gains, saturate(rig, u))


def request_trace(engine, rig, bank, proposal, z, *, reply=None):
    """Ask for a second, already available angle trace only if it could change the action.

    Simulate the command sweeps to price the request. A trace far outside
    every model has no usable conditional decision.
    """
    require(rig.contact is None, "use a workpiece reading")
    active = tuple(range(len(bank.models)))
    select = decide(rig, proposal)
    base = select(active)
    miss = rig.max_cost + 1.0
    if (base.action != "stop" and base.cost <= 0) or len(active) < 2:
        require(reply is None, "no extra motion requested")
        return base

    def rms(x):
        return np.sqrt(np.nanmean(x * x, axis=-1))

    noise = max(1.5 * z.noise, 0.50 * RAD, 1.5 * float(np.median(bank.errors)))
    options = {}
    for j, (name, program) in enumerate(probe_library(rig)):
        sample = Observation(rig.link, program.gains, program.command, z.position, STEP, z.noise)
        y = predicted(engine, rig, bank.models, sample)
        if not np.isfinite(y).all() or y.min() < rig.limits[0] or y.max() > rig.limits[1]:
            continue
        cost = (0.035 + 0.012 * j) * miss
        distance = rms(y[:, None] - y)
        post = np.mean([select(tuple(np.flatnonzero(d <= 2 * noise).tolist())).cost for d in distance])
        options[name] = (
            program,
            y,
            {
                "name": name,
                "cost": cost,
                "rms_deg": float(distance.mean() / RAD),
                "net_saving": float(base.cost - post - cost),
            },
        )
    best = max(options, key=lambda k: options[k][2]["net_saving"], default=None)
    if best is None or options[best][2]["net_saving"] <= 1e-9:
        require(reply is None, "no extra motion requested")
        return base
    program, views, info = options[best]
    request = {
        "requested": True,
        "kind": "trace",
        "cost": info["cost"],
        "name": best,
        "noise_deg": noise / RAD,
        "unmeasured_cost": base.cost,
        "options": [v for _, _, v in options.values()],
        "setpoint_rad": program.command.tolist(),
    }
    if reply is None:
        return Decision("measure", None, active, info["cost"], request)
    require(
        reply.gains == program.gains
        and reply.link == rig.link
        and reply.step == STEP
        and len(reply.command) == len(program.command)
        and np.allclose(reply.command, program.command, rtol=0.0, atol=1e-7)
        and abs(reply.position[0] - z.position[0]) <= noise * 3,
        "reply does not match requested motion",
    )
    views = predicted(engine, rig, bank.models, reply)
    distance = rms(views - reply.position)
    request["reply_rms_deg"] = (distance / RAD).tolist()
    ids = tuple(np.flatnonzero(distance <= 2 * noise).tolist())
    if not ids:
        return Decision(
            "stop",
            None,
            (),
            miss + info["cost"],
            request,
            "No response agrees with this measurement. Check timestamps, readback and the load before ordering parts.",
        )
    d = select(ids)
    d.inquiry = request
    d.cost += info["cost"]
    return d
