"""Public input boundary for one failed joint. Only settings, a drawing and measured angles enter."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

import numpy as np

from forge.io import require

from .choice import Decision, decide, envelope, meter, request_trace
from .design import Program, Proposal, evaluate, solve
from .dynamics import Engine
from .evidence import Explanations, explain
from .identify import Observation
from .task import RAD, STEP, Rig

FIELDS = ("t_s", "command_deg", "angle_deg")
BUDGET = 1536


def observation(rig, u, q, noise_deg=0.23):
    require(type(noise_deg) in (float, int) and 0.001 <= noise_deg <= 4, "check angle resolution")
    z = Observation(rig.link, rig.gains, np.asarray(u, float), np.asarray(q, float), STEP, noise_deg * RAD)
    Program((), rig.gains, z.command).verify(rig)
    require(
        len(z.position) == len(rig.time)
        and np.isfinite(z.position[rig.time >= rig.last - 1.0e-8]).mean() >= 0.65,
        "incomplete final hold. Supply a view covering the entire motion",
    )
    require(
        abs(z.position[0] / RAD - rig.relative_motion[0][1]) <= max(3.0, 4 * noise_deg),
        "check initial joint angle and calibration",
    )
    low, high = rig.limits
    require(
        np.nanmin(z.position) >= low - 4 * z.noise and np.nanmax(z.position) <= high + 4 * z.noise,
        "the observed joint went outside allowed travel. Inspect the rig before redesign",
    )
    return z


def parse_trace(rig, text, noise_deg=0.23):
    require(type(text) is str and len(text) < 512000, "choose a short UTF-8 recording")
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff")), strict=True))
    require(rows and tuple(rows[0]) == FIELDS, "CSV header must be " + ",".join(FIELDS))
    require(
        len(rows) == len(rig.time) + 1 and all(len(r) == 3 for r in rows[1:]),
        "use exactly one row per 10 ms, including both ends",
    )
    clock, commands, angles = zip(*rows[1:], strict=True)
    require(
        np.allclose(np.array(clock, float), rig.time, rtol=0.0, atol=1.0e-6),
        "expected uniform 0.01 s times starting at 0",
    )
    y = np.array([float(x) if x.strip() else np.nan for x in angles])
    require(
        all(not x.strip() or np.isfinite(v) for x, v in zip(angles, y, strict=True)),
        "leave a missing angle blank",
    )
    return observation(rig, np.array(commands, float) * RAD, y * RAD, noise_deg)


def trace_csv(rig, u, q):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(FIELDS)
    for t, a, b in zip(rig.time, u, q, strict=True):
        w.writerow([f"{t:.2f}", f"{a / RAD:.10f}", f"{b / RAD:.10f}" if np.isfinite(b) else ""])
    return out.getvalue()


def available(rig, z):
    """Reject unobservable or internally inconsistent starting conditions."""
    observed = z.position[np.isfinite(z.position)]
    if np.ptp(observed) < max(0.60 * RAD, 3 * z.noise):
        return "Too little measurable motion. Check the shaft coupling, enable signal and angle calibration before changing the drive."
    if np.ptp(z.command) < 1.0 * RAD:
        return "One static command cannot discriminate these responses. Supply a motion recording."
    if rig.contact:
        direction = np.sign(rig.relative_motion[-1][1])
        if np.max(observed * direction) / RAD >= abs(rig.contact.onset[0]):
            return "The declared workpiece may already be engaged. Check its earliest contact angle or provide a free stroke."
    return ""


def fit_issue(rig, z, bank):
    if len(bank.models) < 2:
        return "Only one response survived fitting. Check the nominal drive and supply a different calibration motion."
    if min(bank.errors) > max(1.4 * RAD, 3 * z.noise, 0.36 * rig.angle_deg * RAD):
        return "The observed motion disagrees with every retained model. Check timing, slipping mounts and external contacts before ordering parts."
    return ""


@dataclass
class Session:
    rig: Rig
    z: Observation
    engine: Engine
    bank: Explanations | None = None
    proposal: Proposal | None = None
    issue: str = ""

    def choose(self, *, reading=None, extra=None, query=True):
        """Apply at most one measurement, never by scoring a later execution."""
        if self.issue:
            require(
                reading is None and extra is None,
                "measurement cannot be used with an inconsistent first recording",
            )
            return Decision("stop", None, (), 0.0, refusal=self.issue)
        r, b, p = self.rig, self.bank, self.proposal
        if r.contact:
            require(extra is None, "use the requested workpiece gauge")
            return meter(r, b, p, answer=reading, mode="value" if query else "never")
        require(reading is None, "no workpiece measurement requested")
        if query:
            return request_trace(self.engine, r, b, p, self.z, reply=extra)
        require(extra is None, "unexpected extra trace")
        return decide(r, p)(tuple(range(len(b.models))))


def analyze(rig, z, *, engine=None):
    engine = engine or Engine()
    session = Session(rig, z, engine)
    session.issue = available(rig, z)
    if session.issue:
        return session
    b = explain(engine, rig, [z])
    session.bank = b
    session.issue = fit_issue(rig, z, b)
    if session.issue:
        return session
    if rig.contact and not np.any((b.models[:, 15:17] == 0).all(axis=1)):
        session.issue = (
            "No free stroke model fit. Inspect actual external contacts before pricing a workpiece."
        )
        return session
    session.bank = envelope(rig, b, z)
    session.proposal = solve(
        rig,
        session.bank.models,
        worlds=len(session.bank.models),
        budget=BUDGET,
        engine=engine,
        installed=Program((), rig.gains, z.command),
    )
    return session


def audit(engine, rig, bank, proposal, d):
    """Reintegrate once at twice the resolution before emitting a proposed program."""
    if d.chosen is None:
        return d, None
    program = proposal.programs[d.chosen]
    program.verify(rig)
    models = bank.models[list(d.active)]
    _, q, e, ratios = evaluate(engine, rig, models, [program], refine=2)
    if not np.isfinite(q).all() or ratios.max() > 1.0 + 1.0e-8:
        return Decision(
            "stop",
            None,
            d.active,
            (d.inquiry or {}).get("cost", 0.0),
            inquiry=d.inquiry,
            refusal="The selected motion failed the finer integration check. No command is released.",
        ), None
    return d, (q[0], e[0], ratios[0])
