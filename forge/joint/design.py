"""Synthesize attachment geometry and a common tracking program from competing joint models."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import numpy as np

from forge.io import require

from .dynamics import Engine, moments
from .hardware import inspect, pairs, search_space
from .limits import conflict, holding_floor
from .response import SIZE, demand, response
from .task import RAD, STEP, Eye, Rig, metric


@dataclass
class Program:
    eyes: tuple[Eye, ...]
    gains: tuple[float, float]
    command: np.ndarray
    integral: float = 0.0

    def record(self):
        return {
            "eyes": [e._asdict() for e in self.eyes],
            "kp": float(self.gains[0]),
            "kd": float(self.gains[1]),
            "step_s": STEP,
            **({"trim_per_s": self.integral} if self.integral else {}),
            "setpoint_rad": self.command.tolist(),
        }

    @classmethod
    def restore(cls, d):
        require(
            type(d) is dict
            and set(d) - {"trim_per_s"} == {"eyes", "kp", "kd", "step_s", "setpoint_rad"}
            and d["step_s"] == STEP
            and type(d["eyes"]) is list
            and len(d["eyes"]) <= 2
            and all(
                type(x) is dict
                and set(x) - {"raised"} == {"x", "y", "code", "radius"}
                and type(x.get("raised", False)) is bool
                and type(x["code"]) is str
                for x in d["eyes"]
            )
            and type(d["setpoint_rad"]) is list
            and all(type(x) in (float, int) for x in d["setpoint_rad"]),
            "unknown program",
        )
        return cls(
            tuple(Eye(**v) for v in d["eyes"]),
            (d["kp"], d["kd"]),
            np.array(d["setpoint_rad"], float),
            d.get("trim_per_s", 0.0),
        )

    def verify(self, rig):
        require(
            len(self.eyes) <= 2 and all(isinstance(e, Eye) and e.code in rig.stock for e in self.eyes),
            "unknown layout",
        )
        require(
            len(self.gains) == 2
            and all(
                type(x) in (int, float, np.float64) and lo <= x <= hi
                for x, (lo, hi) in zip(self.gains, [rig.p_range, rig.d_range], strict=True)
            ),
            "gain outside allowed range",
        )
        require(
            type(self.integral) in (int, float)
            and 0 <= self.integral <= 16
            and (not self.integral or rig.readback),
            "trim requires bounded 100 Hz shaft feedback",
        )
        u = self.command
        require(
            u.shape == rig.time.shape
            and np.isfinite(u).all()
            and u.min() >= rig.stroke[0] - 1e-9
            and u.max() <= rig.stroke[1] + 1e-9
            and abs(np.diff(u)).max() <= rig.slew * RAD * STEP + 1e-9,
            "invalid control sequence",
        )
        return inspect(rig, self.eyes)


def saturate(rig, commands):
    """Enforce travel and slew by lower and upper Lipschitz envelopes."""
    delta = rig.slew * RAD * STEP
    u = np.clip(commands, *rig.stroke)
    x = delta * np.arange(u.shape[-1])
    lower = np.maximum.accumulate(u + x, axis=-1) - x
    both = np.maximum.accumulate((lower - x)[..., ::-1], axis=-1)[..., ::-1] + x
    upper = np.minimum.accumulate(u - x, axis=-1) + x
    other = np.minimum.accumulate((upper + x)[..., ::-1], axis=-1)[..., ::-1] - x
    return np.clip((both + other) * 0.5, *rig.stroke)


def initial(rig):
    return Program((), rig.gains, saturate(rig, rig.profile()[0]))


def grid_guards(rig, rod_sets, models, sample_n=57):
    """Inverse-dynamics relaxation of actuator utilization with a *single* fixed assist profile."""
    if not rod_sets:
        return np.empty(0)
    idx = np.unique(np.linspace(0, len(rig.time) - 1, sample_n, dtype=int))
    q, v, acc = (v[idx] for v in rig.profile())
    assist = np.zeros((len(rod_sets), len(q)))
    masses = np.zeros((len(rod_sets), len(q)))
    for j in (0, 1):
        pick = [(i, s[j]) for i, s in enumerate(rod_sets) if len(s) > j]
        if not pick:
            continue
        ids = [i for i, e in pick]
        rods = np.array([e.rod(rig.stock) for i, e in pick])
        tau, _, _ = moments(rods[:, None, :], q[None, :])
        r = -rods[:, 3:4]
        assist[ids] += tau
        masses[ids] += np.array([rig.eye_kg(e) for _, e in pick])[:, None] * (
            r**2 * acc + 9.81 * r * np.sin(q)
        )
    worst = np.zeros(len(rod_sets))
    for p in models:
        wanted = demand(p, rig.link.I, rig.link.G, q, v, acc) + p[5] * np.tanh(12 * v)
        applied = wanted + (1 + p[19] if len(p) == SIZE else 1) * masses - assist
        ratio = np.abs(applied / (1.0 - p[9] * np.sign(applied) * np.tanh(12 * v))) / p[3]
        effort = (
            ratio.max(axis=1)
            + 0.24 * np.mean(ratio**2, axis=1)
            + 1.8 * np.mean(np.maximum(0, ratio - 0.97), axis=1)
        )
        worst = np.maximum(worst, effort)
    return worst


def layouts(rig, models, rng, policy):
    if policy == "motor" or not rig.kits:
        return [()], {"generated": 0, "pairs": 0}
    candidates = search_space(rig, rng)
    singles = [(e,) for e in candidates]
    info = {"generated": len(singles), "pairs": 0}
    if not singles:
        return [()], info

    def ranks(bank):
        if policy == "random":
            return rng.permutation(len(bank))
        if policy == "balance":
            # Static-only comparator. Approximate the holding moment of the nominal load.
            field = np.array([rig.rods(e) for e in bank])
            q = rig.profile()[0][-1]
            target = rig.link.G * np.sin(q)
            score = abs(moments(field[:, :6], q)[0] + moments(field[:, 6:], q)[0] - target)
        else:
            score = grid_guards(rig, bank, models)
        return np.argsort(score, kind="stable")

    order = ranks(singles)
    rods = singles
    if policy != "one":
        pool = [candidates[i] for i in order[:48]]
        if len(candidates) > 48:
            pool += [
                candidates[i] for i in rng.choice(len(candidates), min(len(candidates), 96), replace=False)
            ]
        twos = pairs(rig, pool, rng, budget=512)
        info["pairs"] = len(twos)
        rods = singles + twos
        if twos:
            order = ranks(rods)
    if policy == "hardware":
        return [()] + [rods[i] for i in order], info
    # Keep a cheap solution even if its peak effort is higher, plus diverse layouts.
    selected = [()]
    counts = Counter()
    used = set()
    for i in order:
        layout = rods[i]
        signature = tuple((e.code, e.x // 16, e.y // 16, e.radius // 10) for e in layout)
        if signature in used:
            continue
        used.add(signature)
        k = len(layout)
        if counts[k] >= 12:
            continue
        counts[k] += 1
        selected.append(layout)
        if len(selected) == 25:
            break
    if policy == "balance":
        selected = selected[:2]
    return selected, info


def generate(rig, params, mounts, seeds, rng, feedback):
    """Invert the measured drive model for many different spring layouts and control waveforms."""
    picks = [mounts[j % len(mounts)] for j in range(1, seeds)]
    groups = np.arange(seeds - 1) // len(mounts)
    p = np.where(groups == 0, rig.p_range[1], rng.uniform(*rig.p_range, len(groups)))
    k, ds, b, emf, jr = np.median(params[:, [1, 2, 4, 12, 0]], axis=0)
    damping = (1.65 * np.sqrt((rig.link.I + jr) * p * k) - b - emf) / max(1.0e-8, ds)
    d = np.where(groups <= 1, np.clip(damping, *rig.d_range), rng.uniform(*rig.d_range, len(groups)))
    phase = np.where(groups == 0, 0.0, rng.uniform(-0.20, 0.20, len(groups)))
    lead = np.where(groups == 0, 0.0, rng.uniform(-0.018, 0.042, len(groups)))
    scale = np.where(groups == 0, 1.0, rng.uniform(0.65, 1.25, len(groups)))
    cmds = []
    # Bound temporary arrays on long requests.
    batch = max(1, 180000 // (len(params) * len(rig.time)))
    for a in range(0, len(groups), batch):
        use = slice(a, a + batch)
        q, v, acc = rig.profile(phase[use])
        I, G = np.array([rig.installed(s) for s in picks[use]]).T[:, :, None]
        rods = np.array([rig.rods(s) for s in picks[use]])
        spring = moments(rods[:, None, :6], q)[0] + moments(rods[:, None, 6:], q)[0]
        # The inverse of dry drag is set-valued at rest. Interpolate near zero.
        direction = np.tanh(10 * v)
        curves = []
        for par in params:
            need = demand(par, I, G, q, v, acc) + par[5] * direction - spring
            effort = need / (1 - par[9] * direction * np.tanh(need / 0.02))
            drive = (effort + d[use, None] * par[2] * v) / (p[use, None] * par[1])
            desired = q + scale[use, None] * (drive + par[8] * np.tanh(effort / 0.02)) + par[11]
            curves.append(shift(desired, (lead[use] + par[6]) / STEP))
        u = (
            curves[0]
            if len(params) == 1
            else 0.5 * np.median(curves, axis=0) + 0.25 * (np.max(curves, axis=0) + np.min(curves, axis=0))
        )
        # A measuring policy also needs specialist actions. Use both extremes
        # of the load envelope, without ever reading an actual response.
        if rig.contact is not None and len(curves) > 1:
            group = groups[use]
            u = np.where((group % 4 == 1)[:, None], curves[0], u)
            u = np.where((group % 4 == 2)[:, None], curves[-1], u)
        cmds.extend(saturate(rig, u))
    # Interleave open and closed loop at each geometry. Do not require readback when a fixed command works.
    trims = (
        np.where(
            groups == 0,
            5.5,
            np.where(groups == 1, 0.0, rng.choice([0.0, 2.5, 4.0, 7.0, 10.0], size=len(groups))),
        )
        if feedback
        else np.zeros(len(groups))
    )
    return [
        Program(eyes, (float(p[i]), float(d[i])), cmds[i], float(trims[i])) for i, eyes in enumerate(picks)
    ]


def shift(array, advance):
    """Interpolate each row with its own fractional timing correction."""
    x = np.clip(np.arange(array.shape[1]) + np.asarray(advance)[:, None], 0.0, array.shape[1] - 1.0)
    i = np.minimum(x.astype(int), array.shape[1] - 2)
    low = np.take_along_axis(array, i, axis=1)
    return low + (x - i) * (np.take_along_axis(array, i + 1, axis=1) - low)


def evaluate(engine, rig, params, programs, *, start=None, refine=1):
    """Return predictions from the planner only. Shape is programs by worlds by time."""
    n = len(params)
    m = len(programs)
    require(n > 0 and m > 0, "no plans or models")
    q0 = rig.profile()[0][0] if start is None else start
    bodies = np.array([(*rig.installed(p.eyes), *p.gains, q0, 0.0) for p in programs])
    rods = np.stack([rig.rods(p.eyes) for p in programs])
    command = np.stack([p.command for p in programs])
    models = np.tile(params, (m, 1))
    inputs = [np.repeat(x, n, axis=0) for x in (bodies, command, rods)]
    rates = np.repeat([p.integral for p in programs], n)
    if models.shape[1] == SIZE or rates.any():
        y, ext = response(engine, rig, models, *inputs, rates, details=True, refine=refine)
    else:
        y, ext = engine.simulate(models, inputs[0], inputs[1], STEP, inputs[2], details=True, refine=refine)
    y = y.reshape(m, n, -1)
    ext = ext.reshape(m, n, -1, ext.shape[-1])
    r = metric(rig, y, ext[..., 0])
    saturation = (np.abs(ext[..., 3]) >= np.array(params)[:, 3][None, :, None]).mean(axis=-1)
    drive = np.mean(np.square(ext[..., 1] / np.array(params)[:, 3][None, :, None]), axis=-1)
    effort = 0.10 * saturation + 0.045 * np.nan_to_num(drive, nan=1e4)
    violation = r.max(axis=-1)
    score = violation + effort + 0.12 * r[..., :4].mean(axis=-1)
    return score, y, ext, r


def objective(rig, programs, score, ratios, kind):
    violations = ratios.max(axis=-1)
    # Parts are a secondary expense after meeting every predicted hard constraint.
    prices = np.array([rig.price(p.eyes) for p in programs])
    count = np.array([len(p.eyes) for p in programs])
    robust = np.mean(score, axis=1) * 0.35 + np.max(score, axis=1) * 0.65
    if kind == "average":
        robust = score.mean(axis=1)
    return (
        robust + 0.06 * count + prices / max(1.0, rig.max_cost) * 0.04 + 2.0 * (violations > 1.0).mean(axis=1)
    )


def improve(rig, parents, curves, rng):
    # Iterative learning control. The residual never comes from a hidden trial.
    err = np.nan_to_num(rig.profile()[0] - curves, nan=0.0)
    signed = (
        err[:, 0]
        if err.shape[1] == 1
        else 0.55 * np.median(err, axis=1) + 0.225 * (err.min(axis=1) + err.max(axis=1))
    )
    i = np.arange(len(parents))
    step = np.array([0.6, 1.05, 0.28, 1.45])[i % 4, None]
    advance = np.array([2, 4, 1, 7])[i % 4]
    pad = np.pad(signed, ((0, 0), (4, 4)), mode="edge")
    smoothed = sum(w * pad[:, j : j + signed.shape[1]] for j, w in enumerate(np.hanning(9) / 4))
    request = np.stack([p.command for p in parents]) + step * np.clip(shift(smoothed, advance), -0.20, 0.20)
    # Explore smooth offsets for half the proposals.
    index = np.arange(request.shape[1]) * 8 / (request.shape[1] - 1)
    left = np.minimum(index.astype(int), 7)
    delta = rng.normal(0.0, 0.019, (len(i), 9))
    request += np.where(
        (i % 8)[:, None] >= 4, delta[:, left] + (index - left) * (delta[:, left + 1] - delta[:, left]), 0.0
    )
    return [
        Program(p.eyes, p.gains, u, p.integral) for p, u in zip(parents, saturate(rig, request), strict=True)
    ]


@dataclass
class Proposal:
    program: Program
    alternatives: list[Program]
    selected: int
    losses: np.ndarray
    report: dict
    programs: list[Program]
    ratios: np.ndarray
    objectives: np.ndarray


POLICIES = ("joint", "point", "nominal", "motor", "random", "balance", "average", "one", "hardware", "fixed")


def solve(rig: Rig, models, *, policy="joint", worlds=8, budget=768, seed=171, engine=None, installed=None):
    """Fix one common drive file. No test outcomes can enter the search."""
    require(policy in POLICIES and 1 <= worlds <= 24 and 96 <= budget <= 4096, "invalid search")
    rng = np.random.default_rng(seed)
    engine = engine or Engine()
    before = engine.runs
    bank = np.array(models, float)
    require(
        bank.ndim == 2 and len(bank) and bank.shape[1] in (13, SIZE) and np.isfinite(bank).all(),
        "invalid models",
    )
    params = bank[:worlds]
    if policy == "point":
        params = bank[:1]
    if policy == "nominal":
        params = np.array([rig.motor])
    m = len(params)
    n = budget // m
    require(n >= 12, "allow at least 12 candidates per world")
    mounts, layout_info = layouts(rig, params, rng, policy)
    programs = [initial(rig) if installed is None else installed]
    programs[0].verify(rig)
    require(not programs[0].eyes and not programs[0].integral, "start with an unassisted observation")
    seeds = 2 * n // 3
    if policy == "hardware":
        programs.extend(Program(eyes, rig.gains, programs[0].command) for eyes in mounts[1:n])
        n = len(programs)
    else:
        mounts = mounts[: max(2, seeds // 2)]
        programs.extend(generate(rig, params, mounts, seeds, rng, rig.readback and policy != "fixed"))

    cost = []
    curves = []
    ratios = []

    def test(fresh):
        score, y, _, r = evaluate(engine, rig, params, fresh)
        cost.extend(objective(rig, fresh, score, r, policy))
        curves.extend(y)
        ratios.extend(r)

    test(programs)
    while len(programs) < n:
        order = np.argsort(cost, kind="stable")
        count = min(max(8, n // 8), n - len(programs))
        ids = order[np.arange(count) // 4]
        fresh = improve(rig, [programs[i] for i in ids], np.stack([curves[i] for i in ids]), rng)

        programs.extend(fresh)
        test(fresh)
    # Prefer a software repair if it passes on every model. Then minimize new
    # parts and price. The mean-only ablation uses its own ranking.
    limits = np.array(ratios).max(axis=-1)
    complete = np.all(limits <= 1.0, axis=1)

    def key(i):
        p = programs[i]
        if policy == "average":
            return (float(cost[i]),)
        if complete[i]:
            return (0, len(p.eyes), round(rig.price(p.eyes), 4), float(cost[i]))
        return (1, float(cost[i]))

    best = min(range(n), key=key)
    if complete[0]:
        best = 0
    p = programs[best]
    p.verify(rig)
    alt = np.argsort(np.array(cost))
    short = [0, best]
    for j in alt:
        if len(short) >= 12:
            break
        if all(
            programs[i].eyes != programs[j].eyes
            or programs[i].integral != programs[j].integral
            or np.max(abs(programs[i].command - programs[j].command)) >= 0.08
            for i in short
        ):
            short.append(int(j))
    worlds_ok = limits[best] <= 1.0
    report = {
        **layout_info,
        "simulations": engine.runs - before,
        "programs": len(programs),
        "distinct": len({(p.eyes, p.gains, p.integral, p.command.tobytes()) for p in programs}),
        "retained": len(params),
        "passes": int(worlds_ok.sum()),
        "worst": float(limits[best].max()),
        "action": "keep"
        if best == 0 and complete[0]
        else ("rebuild" if p.eyes else "program")
        if complete[best]
        else "stop",
        "predicted": worlds_ok.tolist(),
        "price": rig.price(p.eyes),
        "limits": {"hold": holding_floor(rig, params), "common": conflict(rig, params)},
    }
    return Proposal(
        p,
        [programs[i] for i in short],
        best,
        limits[short].T,
        report,
        programs,
        np.array(ratios),
        np.array(cost),
    )
