"""Analytical fixtures, never written to a trial ledger or counted as field data."""

from __future__ import annotations
import copy
import unittest

from forge.forecast import propose, score
from forge.io import STUDY, read


class Forecast(unittest.TestCase):
    def setUp(self):
        self.bank = read(STUDY / "decision-bank.json")
        self.first = "pair-96-8x24-d4"
        self.second = "pair-112-8x24-p2"
        self.obs = {
            "result": "fail",
            "trial_id": "fixture-A",
            "design_sha256": self.bank["controls"][self.first],
            "camera": "blocked",
            "approach_frame": 80,
            "course_sha256": "fixture",
            "clip_sha256": "clip-A",
        }
        self.trial = {
            "variant": self.second,
            "trial_id": "fixture-B",
            "result": "pass",
            "clip_sha256": "clip-B",
            "new_capture": True,
            "operator_reviewed": True,
            "course_sha256": "fixture",
            "design_sha256": self.bank["controls"][self.second],
        }

    def test_out_of_build_score(self):
        for guard, reading in (
            (False, None),
            (False, ["speed", "normal"]),
            (True, None),
            (True, ["grip", "low"]),
        ):
            forecast = propose(
                self.bank, self.first, self.obs, self.bank["controls"], guard=guard, reading=reading
            )
            self.assertAlmostEqual(sum(forecast["model"]["physics_weights"].values()), 1.0)
            self.assertNotIn(self.first, forecast["model"]["predictions"])
            for y in (True, False):
                result = score(
                    forecast,
                    forecast["fingerprint"],
                    {**self.trial, "result": "pass" if y else "fail"},
                    self.second,
                )
                p = forecast["model"]["predictions"][self.second]
                self.assertAlmostEqual(result["change"], (p["posterior"] - y) ** 2 - (p["prior"] - y) ** 2)

    def test_no_self_validation(self):
        frozen = propose(self.bank, self.first, self.obs, self.bank["controls"], guard=True)
        for key in ("clip_sha256", "trial_id", "design_sha256"):
            with self.assertRaises(ValueError):
                score(frozen, frozen["fingerprint"], {**self.trial, key: self.obs[key]}, self.second)
        same_layout = "pair-96-8x24-p2"
        with self.assertRaises(ValueError):
            score(
                frozen,
                frozen["fingerprint"],
                {**self.trial, "design_sha256": self.bank["controls"][same_layout]},
                same_layout,
            )
        with self.assertRaises(ValueError):
            score(frozen, "after-the-fact", self.trial, self.second)
        with self.assertRaises(ValueError):
            score(frozen, frozen["fingerprint"], {**self.trial, "operator_reviewed": False}, self.second)
        with self.assertRaises(ValueError):
            score(frozen, frozen["fingerprint"], {**self.trial, "course_sha256": "other"}, self.second)
        tampered = copy.deepcopy(frozen)
        tampered["model"]["predictions"][self.second]["posterior"] = 0.5
        with self.assertRaises(ValueError):
            score(tampered, frozen["fingerprint"], self.trial, self.second)


if __name__ == "__main__":
    unittest.main()
