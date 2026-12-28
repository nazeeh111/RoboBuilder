"""Held-out data must not enter the fit or the post-failure decision."""

from __future__ import annotations

import copy
import unittest
from pathlib import Path
from unittest.mock import patch

from checks import learn_agreement, short_deck
from forge import agreement
from forge.forecast import propose, score
from forge.io import STUDY, read
from forge.lab import choose
from forge.loop import guarded_action


class Agreement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = read(STUDY / "decision-bank.json")
        cls.programs = sorted(cls.bank["controls"])
        cls.first = "pair-96-8x24-d4"
        cls.policy = agreement.Policy()
        cls.observation = {
            "camera": "short",
            "approach_frame": 13,
            "grip": None,
            "motor_scale": None,
            "design_sha256": cls.bank["controls"][cls.first],
            "result": "fail",
            "course_sha256": "test",
            "trial_id": "anchor",
            "clip_sha256": "camera-a",
        }

    def test_exclusion(self):
        development, _ = learn_agreement.cells()
        future, _ = short_deck.cells()
        self.assertTrue(set(future).isdisjoint(self.policy.fit["bins"]))
        self.assertLess(max(v[2] for v in future.values()), min(v[2] for v in development.values()))
        permitted = {p.resolve() for p in agreement.SOURCES.values()}
        loaded = []

        def audited(path):
            loaded.append(Path(path).resolve())
            return read(path)

        with patch.object(agreement, "read", side_effect=audited):
            result = learn_agreement.fit()
        self.assertEqual(set(loaded), permitted)
        self.assertEqual(result, self.policy.fit)

    def test_two_models_and_explicit_price(self):
        p = self.policy.decide(self.programs, self.first, self.observation)
        for key, estimate in p["success"].items():
            self.assertAlmostEqual(estimate, min(v[key] for v in p["by_engine"].values()))
        for key, value in p["net_value"].items():
            self.assertAlmostEqual(value, min(p["net_by_engine"][key].values()))
        if p["request"]:
            self.assertGreater(p["net_value"][p["request"]], 0)
        self.assertNotIn(self.first, p["choices"])
        seen = []
        decisions, sensor = choose(
            self.programs,
            self.bank["prior"],
            self.first,
            self.observation,
            lambda k: seen.append(k),
            agreement=True,
            measure=False,
        )
        self.assertFalse(seen)
        self.assertIsNone(sensor)
        self.assertNotEqual(decisions[-1]["action"], "measure")
        self.assertEqual(
            guarded_action([self.first], self.bank["prior"], self.first, self.observation, agreement=True)[
                "action"
            ],
            "stop",
        )

    def test_forecast_recompute_and_reject_virtual(self):
        key = "pair-112-8x24-p2"
        later = {
            "design_sha256": self.bank["controls"][key],
            "trial_id": "independent",
            "clip_sha256": "camera-b",
            "result": "pass",
            "operator_reviewed": True,
            "new_capture": True,
            "course_sha256": "test",
        }
        forecast = propose(
            self.bank, self.first, self.observation, self.programs, guard=False, agreement=True
        )
        result = score(forecast, forecast["fingerprint"], later, key)
        data = forecast["model"]["predictions"][key]
        self.assertAlmostEqual(result["brier"]["corrected_ensemble"], (1 - data["posterior"]) ** 2)
        fixture = propose(
            self.bank,
            self.first,
            {**self.observation, "synthetic": True},
            self.programs,
            guard=False,
            agreement=True,
        )
        with self.assertRaisesRegex(ValueError, "synthetic"):
            score(fixture, fixture["fingerprint"], later, key)
        edited = copy.deepcopy(self.policy.fit)
        edited["engines"]["spatial"]["digest"] = "different"
        with self.assertRaisesRegex(ValueError, "training rows"):
            agreement.Policy(edited)


if __name__ == "__main__":
    unittest.main()
