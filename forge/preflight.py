"""Experimental choice of motor schedule from a paid displacement reading.

Only measurements at the four development settings and the announced operating
regime are available at decision time. The measured signal is synthetic.
"""

from __future__ import annotations

import math

from .io import require

PRIOR = {
    "uncertain": dict.fromkeys(("nominal", "low", "medium", "high"), 0.25),
    "controlled": {"nominal": 0.98, "low": 0.02 / 3, "medium": 0.02 / 3, "high": 0.02 / 3},
}
SCHEDULES = ("d0", "d4", "early")
STD = 1.5
FEE = 0.1
REWARD = 5.0


def cleared(result):
    """Final-second conservative tyre bound using the model radius and height."""
    if not result["contained"]:
        return {"success": False, "margin_mm": None}
    window = result["window"]
    p = window["last_centres_mm"]
    edge = min(
        min(v[0] for v in p) - 406.151 - 31.32,
        758.151 - max(v[0] for v in p) - 31.32,
        152 - max(abs(v[1]) for v in p) - 10,
    )
    margin = round(edge - window["last_range_mm"], 5)
    return {"success": margin >= 3.0, "margin_mm": margin}


class Selector:
    def __init__(self, table, regime):
        require(regime in PRIOR and set(table) == PRIOR[regime].keys(), "unrecognized development data")
        self.prior = PRIOR[regime]
        keys = set(table["nominal"]["labels"])
        self.programs = tuple(k for k in SCHEDULES if k in keys)
        require(keys in (set(SCHEDULES), set(SCHEDULES[:2])), "missing approved program")
        self.table = table
        for item in table.values():
            require(
                set(item) == {"mm", "labels"}
                and math.isfinite(item["mm"])
                and item["labels"].keys() == keys
                and all(type(v) is bool for v in item["labels"].values()),
                "invalid development record",
            )
        self.fixed, self.pre = self.choice(self.prior)
        grid_start = math.floor(4 * (min(t["mm"] for t in table.values()) - 7 * STD))
        grid_end = math.ceil(4 * (max(t["mm"] for t in table.values()) + 7 * STD))
        prior_total = 0.0
        expected = 0.0
        for i in range(grid_start, grid_end + 1):
            weights = self.likelihood(i / 4)
            _, p = self.choice(weights)
            prior_total += sum(weights.values())
            expected += sum(weights.values()) * p
        self.post = expected / prior_total
        self.net = REWARD * (self.post - self.pre) - FEE

    def choice(self, weights):
        n = sum(weights.values())
        scores = {
            k: sum(self.table[s]["labels"][k] * w for s, w in weights.items()) / n for k in self.programs
        }
        top = max(scores, key=scores.get)
        return top, scores[top]

    def likelihood(self, mm):
        return {
            k: self.prior[k] * math.exp(-0.5 * ((v["mm"] - mm) / STD) ** 2) for k, v in self.table.items()
        }

    def decide(self, policy, read_sensor):
        require(policy in ("fixed", "blind", "always", "value"), "unknown arm")
        request = policy == "always" or (policy == "value" and self.net > 0.0)
        if not request:
            return {"read_mm": None, "program": "d0" if policy == "fixed" else self.fixed}
        value = read_sensor()
        require(math.isfinite(value), "missing reading")
        # Subtract a common log likelihood so an extreme observation cannot underflow all weights.
        logp = {
            k: math.log(self.prior[k]) - 0.5 * ((v["mm"] - value) / STD) ** 2 for k, v in self.table.items()
        }
        total = max(logp.values())
        key, _ = self.choice({k: math.exp(z - total) for k, z in logp.items()})
        return {"read_mm": value, "program": key}

    def forecast(self):
        return {
            "no_reading": self.fixed,
            "before": round(self.pre, 10),
            "after": round(self.post, 10),
            "net_value": round(self.net, 10),
            "ask": self.net > 0.0,
        }
