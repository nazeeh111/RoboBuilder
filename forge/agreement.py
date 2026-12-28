"""Learn from paired simulation failures, then price a decision under both engines.

This module only consumes development worlds. The held-out physics evaluator
receives emitted symbols, and never supplies alternative outcomes to the planner.
"""

from __future__ import annotations

from collections import defaultdict
import math

import numpy as np

from .active import PRICE, SCORE, chassis
from .io import STUDY, read, digest, require
from .rescue import BINS

HOME = STUDY / "agreement"
SOURCES = {"planar": STUDY / "rescue/oracle.json", "spatial": STUDY / "spatial/oracle.json"}


def samples():
    return {key: read(path) for key, path in SOURCES.items()}


def fit_engine(bank):
    """Predict every alternative program from one failure, leaving whole cells out."""
    names = sorted(bank)
    ids = sorted(bank[names[0]])
    require(
        len(names) == 60 and len(ids) == 12 and all(set(bank[i]) == set(ids) for i in names),
        "different development coverage",
    )
    group = np.array([i.split("/")[0] for i in names])
    outcome = np.array([[float(bank[i][k]["passed"]) for k in ids] for i in names])
    folds = sorted(set(group))
    require(len(folds) == 12, "wrong training groups")
    rows = []
    for frames in (1, 2, 4, 8):
        for mismatch in (0.1, 0.4, 1.0):
            error = defaultdict(list)
            for j, first in enumerate(ids):
                examples = [bank[k][first] for k in names]
                times = np.array([row["approach_frame"] for row in examples])
                cue = np.array([row["camera"] for row in examples])
                failed = outcome[:, j] == 0
                weight = np.exp(-np.abs(times[:, None] - times[None, :]) / frames)
                weight *= np.where(cue[:, None] == cue[None, :], 1.0, mismatch)
                weight *= failed[None, :] & (group[:, None] != group[None, :])
                # A cell is removed for every program, including the target column.
                require(not np.any(weight[group[:, None] == group[None, :]]), "training leak")
                denom = weight.sum(axis=1)
                require(np.all(denom[failed] > 0), "no out-of-cell support")
                pred = weight @ outcome / np.maximum(denom[:, None], 1e-100)
                mse = (pred - outcome) ** 2
                for i in np.flatnonzero(failed):
                    error[str(group[i])].append(float(np.mean(np.delete(mse[i], j))))
            # Per-cell averaging prevents difficult cells with many failed anchors dominating the fit.
            losses = {k: round(math.fsum(v) / len(v), 12) for k, v in sorted(error.items())}
            rows.append(
                {
                    "frames": frames,
                    "mismatch": mismatch,
                    "loss": round(math.fsum(losses.values()) / len(losses), 12),
                    "by_cell": losses,
                }
            )
    winner = min(rows, key=lambda v: (v["loss"], -v["frames"], -v["mismatch"]))
    return {
        "digest": digest(bank),
        "folds": folds,
        "grid": rows,
        "frames": winner["frames"],
        "mismatch": winner["mismatch"],
        "loss": winner["loss"],
    }


class Policy:
    def __init__(self, fit=None):
        self.fit = fit if fit is not None else read(HOME / "fit.json")
        self.banks = samples()
        for engine, values in self.banks.items():
            require(self.fit["engines"][engine]["digest"] == digest(values), "unrecognized training rows")
        require(
            set(self.banks["planar"]) == set(self.banks["spatial"]) == set(self.fit["bins"]),
            "mismatched contexts",
        )

    def belief(self, first, cue):
        require(
            cue["camera"] in ("blocked", "tip", "long", "short")
            and type(cue["approach_frame"]) is int
            and 0 <= cue["approach_frame"] <= 80,
            "need a timed failure",
        )
        out = {}
        for engine, bank in self.banks.items():
            fit = self.fit["engines"][engine]
            weights = {}
            for i, setting in bank.items():
                obs = setting[first]
                if obs["passed"]:
                    continue
                dt = abs(obs["approach_frame"] - cue["approach_frame"])
                weights[i] = math.exp(-dt / fit["frames"]) * (
                    1.0 if cue["camera"] == obs["camera"] else fit["mismatch"]
                )
            denom = math.fsum(weights.values())
            require(denom > 0, "no failure support")
            out[engine] = {i: w / denom for i, w in weights.items()}
        return out

    def options(self, allowed, first, weights):
        estimates = {}
        for e, bank in self.banks.items():
            estimates[e] = {
                k: math.fsum(w * bank[i][k]["passed"] for i, w in weights[e].items())
                for k in allowed
                if k != first
            }
        chance = {k: min(v[k] for v in estimates.values()) for k in allowed if k != first}
        price = {k: PRICE["attempt"] + PRICE["fabricate"] * (chassis(first) != chassis(k)) for k in chance}
        net = {k: SCORE * p - price[k] for k, p in chance.items()}
        best = max([0.0, *net.values()])
        choices = sorted(k for k, v in net.items() if v > 0 and v >= best - 0.25)
        selected = max(choices, key=net.get) if choices else None
        utility = {
            e: (SCORE * p[selected] - price[selected] if selected else 0.0) for e, p in estimates.items()
        }
        return {
            "choices": choices,
            "top": selected,
            "success": chance,
            "by_engine": estimates,
            "engine_utilities": utility,
            "value": best,
        }

    def decide(self, allowed, first, cue, *, measure=True):
        require(first in allowed, "missing first attempt")
        belief = self.belief(first, cue)
        plain = self.options(allowed, first, belief)
        gains = {}
        branches = {}
        values = {}
        for kind, labels in BINS.items():
            expected = dict.fromkeys(belief, 0.0)
            branches[kind] = {}
            for label in labels:
                evidence = {}
                probability = {}
                for e, posterior in belief.items():
                    weight = {
                        i: w * (0.9 if self.fit["bins"][i][kind] == label else 0.05)
                        for i, w in posterior.items()
                    }
                    probability[e] = math.fsum(weight.values())
                    evidence[e] = {i: v / probability[e] for i, v in weight.items()}
                alternative = self.options(allowed, first, evidence)
                branches[kind][label] = alternative
                for e, utility in alternative["engine_utilities"].items():
                    expected[e] += probability[e] * utility
            gains[kind] = {
                e: v - plain["engine_utilities"][e] - PRICE["measure"] for e, v in expected.items()
            }
            values[kind] = min(gains[kind].values())
        chosen = max(values, key=values.get)
        ask = chosen if measure and values[chosen] > 1e-9 else None
        return {
            **plain,
            "request": ask,
            "action": "measure" if ask else "continue" if plain["choices"] else "stop",
            "net_value": values,
            "net_by_engine": gains,
            "support": min(len(b) for b in belief.values()),
            "effective_worlds": {e: 1 / math.fsum(w * w for w in row.values()) for e, row in belief.items()},
            "after": branches[ask] if ask else {},
        }
