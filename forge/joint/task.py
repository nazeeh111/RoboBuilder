"""A calibrated vertical hinge, its stock, an unchanged task and a proposed refit. SI internally."""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from forge.io import require

from .dynamics import PARAMETERS, Link

RAD = np.pi / 180.0
STEP = 0.01
HUB = 12.0
EYE_KG = 0.0025


def number(d, k, lo, hi):
    x = d.get(k)
    require(type(x) in (float, int) and lo <= x <= hi, f"{k} must be in [{lo}, {hi}]")
    return float(x)


def exact(d, required, optional=()):
    require(
        type(d) is dict and set(required) <= set(d) <= set(required) | set(optional),
        "expected " + ", ".join(required),
    )


@dataclass(frozen=True)
class Spring:
    code: str
    k: float
    free: float
    travel: float
    rated: float
    count: int
    cost: float

    @classmethod
    def parse(cls, d):
        exact(d, ("code", "N_per_m", "free_mm", "travel_mm", "max_N", "count", "cost"))
        require(
            type(d["code"]) is str and re.fullmatch("[A-Za-z0-9][a-zA-Z0-9_-]{0,29}", d["code"]),
            "invalid part code",
        )
        require(type(d["count"]) is int, "spring count must be integral")
        return cls(
            d["code"],
            number(d, "N_per_m", 1, 900),
            number(d, "free_mm", 10, 300),
            number(d, "travel_mm", 1, 200),
            number(d, "max_N", 0.1, 60),
            int(number(d, "count", 0, 99)),
            number(d, "cost", 0, 1000),
        )


class Eye(NamedTuple):
    code: str
    x: int
    y: int
    radius: int
    raised: bool = False

    def rod(self, stock):
        s = stock[self.code]
        return (self.x / 1000, self.y / 1000, 0.0, -self.radius / 1000, s.k, s.free / 1000)


@dataclass(frozen=True)
class Contact:
    """Optional passive workpiece outside the stalled joint's observed range."""

    onset: tuple[float, float]
    rated: float
    precision: float
    price: float
    miss: float

    @classmethod
    def parse(cls, c, goal):
        exact(c, ("onset_deg", "max_Nm", "gauge_error_Nm", "full_read_cost", "miss_cost"))
        onset = c["onset_deg"]
        require(
            type(onset) is list
            and len(onset) == 2
            and all(type(x) in (int, float) and 0 < abs(x) < abs(goal) and x * goal > 0 for x in onset)
            and abs(onset[0]) <= abs(onset[1]) <= abs(goal) - 3,
            "order possible contact angles in direction of final hold",
        )
        top = number(c, "max_Nm", 0.005, 12)
        return cls(
            tuple(onset),
            top,
            number(c, "gauge_error_Nm", 0.00001, top),
            number(c, "full_read_cost", 0, 2000),
            number(c, "miss_cost", 0.01, 10000),
        )


@dataclass(frozen=True)
class Rig:
    link: Link
    motor: tuple[float, ...]
    gains: tuple[float, float]
    p_range: tuple[float, float]
    d_range: tuple[float, float]
    limits: tuple[float, float]
    stroke: tuple[float, float]
    slew: float
    width: int
    height: int
    grid: int
    pickups: tuple[int, int]
    kits: int
    stock: dict[str, Spring]
    angle_deg: float
    peak_deg: float
    hold_deg: float
    speed_deg: float
    depth_mm: int
    mount_cost: float
    max_cost: float
    relative_motion: tuple[tuple[float, float], ...]
    readback: bool = False
    contact: Contact | None = None
    cap_height: float | None = None
    extra_mass: float = 0.0
    extra_cost: float = 0.0

    @property
    def envelope(self):
        return np.radians(
            [
                min(q for _, q in self.relative_motion) - self.peak_deg,
                max(q for _, q in self.relative_motion) + self.peak_deg,
            ]
        )

    @property
    def duration(self):
        return self.relative_motion[-1][0]

    @property
    def time(self):
        return np.arange(round(self.duration / STEP) + 1) * STEP

    @property
    def last(self):
        return self.relative_motion[-2][0]

    def profile(self, phase=0.0):
        """Minimum jerk moves between prescribed dwells. Timings and endpoints stay fixed.
        The optional phase shape changes the internal feed-forward profile only."""
        t = self.time
        phase = np.asarray(phase)[..., None]
        q = np.full((*phase.shape[:-1], len(t)), self.relative_motion[0][1] * RAD)
        v = np.zeros_like(q)
        acc = np.zeros_like(q)
        for (a, x), (b, y) in zip(self.relative_motion, self.relative_motion[1:]):
            m = (t > a) & (t <= b + 1e-10)
            f = (t[m] - a) / (b - a)
            s = f + phase * f * (1 - f)
            rate = (1 + phase * (1 - 2 * f)) / (b - a)
            h = 10 * s**3 - 15 * s**4 + 6 * s**5
            ds = 30 * s**2 * (1 - s) ** 2
            dds = 60 * s * (1 - s) * (1 - 2 * s)
            q[..., m] = (x + (y - x) * h) * RAD
            v[..., m] = (y - x) * ds * rate * RAD
            acc[..., m] = (y - x) * (dds * rate**2 - ds * 2 * phase / (b - a) ** 2) * RAD
        return q, v, acc

    def eye_kg(self, e):
        return EYE_KG + (self.extra_mass if e.raised else 0.0)

    def installed(self, eyes):
        """Mounted eyes add concentrated inertia and a gravity moment."""
        inertia = self.link.I + sum(self.eye_kg(e) * (e.radius / 1000) ** 2 for e in eyes)
        gravity = self.link.G + sum(9.81 * self.eye_kg(e) * e.radius / 1000 for e in eyes)
        return float(inertia), float(gravity)

    def rods(self, eyes):
        return np.array([x for e in eyes for x in e.rod(self.stock)] + [0.0] * (12 - len(eyes) * 6), float)

    def price(self, eyes):
        return (
            sum(self.stock[e.code].cost + self.extra_cost * e.raised for e in eyes)
            + len(eyes) * self.mount_cost
        )

    @classmethod
    def parse(cls, d):
        exact(d, ("link", "servo", "fixture", "parts", "goal", "motion_s_deg"), ("workpiece",))
        l = d["link"]
        m = d["servo"]
        f = d["fixture"]
        g = d["goal"]
        exact(l, ("arm_mm", "arm_g", "load_radius_mm", "load_g", "load_inertia_kg_m2"))
        link = Link(
            number(l, "arm_mm", 50, 500) / 1000,
            number(l, "arm_g", 2, 2500) / 1000,
            number(l, "load_radius_mm", 0, 600) / 1000,
            number(l, "load_g", 0, 3000) / 1000,
            number(l, "load_inertia_kg_m2", 0, 0.1),
        )

        def pair(k, lo, hi):
            vals = m[k]
            require(
                type(vals) is list
                and len(vals) == 2
                and all(type(x) in (float, int) and lo <= x <= hi for x in vals)
                and vals[0] <= vals[1],
                "invalid range " + k,
            )
            return tuple(vals)

        exact(
            m,
            ("nominal", "initial_gains", "kp", "kd", "travel_deg", "command_deg", "slew_deg_s"),
            ("readback_100hz",),
        )
        require(type(m.get("readback_100hz", False)) is bool, "readback_100hz must be boolean")
        exact(m["nominal"], PARAMETERS)
        limits = tuple(
            zip(
                (1e-5, 0.001, 0, 0.02, 0, 0, 0, 0, 0, 0, -1.0, -0.2, 0),
                (0.08, 20.0, 10.0, 16.0, 1.5, 1.5, 0.12, 0.1, 0.15, 0.48, 1.0, 0.2, 1.5),
                strict=True,
            )
        )
        motor = tuple(number(m["nominal"], k, *lim) for k, lim in zip(PARAMETERS, limits, strict=True))
        pr, dr = pair("kp", 0.05, 300), pair("kd", 0, 500)
        gains = m["initial_gains"]
        require(
            type(gains) is list
            and len(gains) == 2
            and all(
                type(x) in (float, int) and a <= x <= b for x, (a, b) in zip(gains, (pr, dr), strict=True)
            ),
            "invalid initial gains",
        )
        require(motor[1] * pr[1] <= 200 and motor[2] * dr[1] <= 5.0, "outside supported servo scale")
        travel = tuple(np.array(pair("travel_deg", -180, 180)) * RAD)
        stroke = tuple(np.array(pair("command_deg", -180, 180)) * RAD)
        exact(
            f,
            (
                "width_mm",
                "height_mm",
                "pitch_mm",
                "pickup_mm",
                "kits",
                "available_depth_mm",
                "kit_cost",
                "budget",
            ),
            ("bridge",),
        )
        cap = None
        weight = fee = 0.0
        if "bridge" in f:
            opt = f["bridge"]
            exact(opt, ("axle_end_mm", "moving_extra_g", "cost"))
            cap = number(opt, "axle_end_mm", 0, 100)
            weight = number(opt, "moving_extra_g", 0, 40) / 1000.0
            fee = number(opt, "cost", 0, 1000)

        def integer(k, lo, hi):
            require(type(f[k]) is int, k + " must be an integer")
            return int(number(f, k, lo, hi))

        width, height = integer("width_mm", 80, 450), integer("height_mm", 80, 450)
        grid = integer("pitch_mm", 1, 10)
        pickups = f["pickup_mm"]
        require(
            type(pickups) is list
            and len(pickups) == 2
            and all(type(v) is int for v in pickups)
            and 20 <= pickups[0] <= pickups[1] <= round(link.bar * 1000) - 7,
            "pickup span outside arm",
        )
        parts = d["parts"]
        require(type(parts) is list and len(parts) <= 30, "expected a small spring inventory")
        stock = {s.code: s for s in map(Spring.parse, parts)}
        require(len(stock) == len(parts), "duplicate part")
        exact(g, ("mean_deg", "peak_deg", "hold_deg", "hold_speed_deg_s"))
        moves = d["motion_s_deg"]
        require(
            type(moves) is list
            and 3 <= len(moves) <= 32
            and all(
                type(v) is list
                and len(v) == 2
                and all(type(n) in (int, float) and np.isfinite(n) for n in v)
                and 0 <= v[0] <= 8
                and abs(v[0] * 100 - round(v[0] * 100)) < 1e-6
                and travel[0] <= v[1] * RAD <= travel[1]
                for v in moves
            ),
            "specify times at 10 ms resolution and angles within travel",
        )
        require(
            moves[0][0] == 0
            and moves[-1][0] >= 0.5
            and moves[-1][1] == moves[-2][1]
            and moves[-1][0] - moves[-2][0] >= 0.24999
            and all(y[0] - x[0] >= 0.11999 for x, y in itertools.pairwise(moves)),
            "start at zero seconds, allow 120 ms per segment and 250 ms final hold",
        )
        rig = cls(
            link,
            motor,
            tuple(gains),
            pr,
            dr,
            travel,
            stroke,
            number(m, "slew_deg_s", 1, 3000),
            width,
            height,
            grid,
            tuple(pickups),
            integer("kits", 0, 2),
            stock,
            number(g, "mean_deg", 0.05, 40),
            number(g, "peak_deg", 0.1, 90),
            number(g, "hold_deg", 0.05, 15),
            number(g, "hold_speed_deg_s", 1, 180),
            integer("available_depth_mm", 0, 100),
            number(f, "kit_cost", 0, 1000),
            number(f, "budget", 0, 2000),
            tuple(map(tuple, moves)),
            m.get("readback_100hz", False),
            Contact.parse(d["workpiece"], moves[-1][1]) if "workpiece" in d else None,
            cap,
            weight,
            fee,
        )
        require(
            0.0 < rig.angle_deg <= rig.peak_deg
            and rig.hold_deg <= rig.peak_deg
            and np.all(np.array(stroke) / RAD >= -180.001),
            "invalid goal",
        )
        return rig


def metric(rig, angle, speed):
    """Normalized violations. A value above one is a failed constraint."""
    n = angle.shape[-1]
    target = rig.profile()[0]
    require(angle.shape == speed.shape and n == len(target), "wrong trial length")
    error = np.abs(angle - target) / RAD
    held = rig.time >= rig.last - 1e-8
    low, high = rig.limits
    ratios = np.stack(
        (
            np.mean(error, axis=-1) / rig.angle_deg,
            np.max(error, axis=-1) / rig.peak_deg,
            np.max(error[..., held], axis=-1) / rig.hold_deg,
            np.max(np.abs(speed[..., held]), axis=-1) / (RAD * rig.speed_deg),
            np.maximum(low - angle.min(axis=-1), angle.max(axis=-1) - high) / RAD + 1,
        ),
        axis=-1,
    )
    return np.nan_to_num(ratios, nan=1e4, posinf=1e4, neginf=-1e4)
