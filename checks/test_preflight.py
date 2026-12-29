"""Keep the measurement choice prospective and count every diagnostic run."""

from __future__ import annotations

import unittest

from checks.containment import SELECT, VERIFY
from checks.preflight import POLICIES, SEEDS, actions, cases, train
from forge.io import STUDY, digest, read
from forge.landing import source
from forge.preflight import Selector, cleared


class MeasurementChecks(unittest.TestCase):
    def setUp(self):
        self.table = {
            "low": {"mm": 111.0, "labels": {"d0": False, "d4": True}},
            "nominal": {"mm": 123.0, "labels": {"d0": True, "d4": True}},
            "medium": {"mm": 135.0, "labels": {"d0": True, "d4": False}},
            "high": {"mm": 147.0, "labels": {"d0": False, "d4": False}},
        }

    def test_no_peeking_or_assay_on_a_tie(self):
        def forbidden():
            self.fail("read an unpaid observation")

        limited = Selector(self.table, "controlled")
        self.assertEqual(limited.decide("value", forbidden), {"program": "d0", "read_mm": None})
        unknown = Selector(self.table, "uncertain")
        self.assertEqual(unknown.fixed, "d0")
        self.assertEqual(unknown.decide("blind", forbidden)["program"], "d0")
        self.assertEqual(unknown.decide("fixed", forbidden)["program"], "d0")
        self.assertTrue(unknown.forecast()["ask"])
        self.assertEqual(unknown.decide("value", lambda: 111.0)["program"], "d4")
        self.assertEqual(unknown.decide("value", lambda: 135.0)["program"], "d0")
        for r in self.table.values():
            r["mm"] = 120.0
        self.assertFalse(Selector(self.table, "uncertain").forecast()["ask"])

    def test_no_hidden_conditions(self):
        self.assertEqual(16, len(cases()))
        prior = {tuple(k) for k in (*SELECT.values(), *VERIFY.values())}
        self.assertFalse(prior.intersection(tuple(k) for k in cases().values()))
        rolls = {k: {"mm": 120.0} for k in cases()}
        rows = actions(self.table, rolls)
        self.assertEqual(len(rows), 16 * len(SEEDS) * len(POLICIES))
        self.assertEqual(sum(r["read_mm"] is not None for r in rows), 120)
        for name in rolls:
            for seed in SEEDS:
                z = [r["read_mm"] for r in rows if r["cell"] == name and r["seed"] == seed]
                self.assertEqual(len({n for n in z if n is not None}), 1)
        with self.assertRaisesRegex(ValueError, "four earlier"):
            train({}, rolls)

    def test_centres_are_not_the_tyre(self):
        records = source()["screen"]["pair-96-8x24-d0"]
        self.assertTrue(all(r["contained"] for r in records.values()))
        self.assertFalse(cleared(records["high"])["success"])
        self.assertAlmostEqual(cleared(records["high"])["margin_mm"], -19.6423, places=4)
        self.assertFalse(cleared(records["low"])["success"])
        self.assertTrue(cleared(records["nominal"])["success"])
        self.assertTrue(cleared(records["medium"])["success"])

    def test_decisions_use_only_the_four_development_labels_and_paid_motion(self):
        raw = read(STUDY / "harness/preflight.json")
        result = read(STUDY / "harness/value.json")
        # Reconstruct the saved choices without passing any ramp outcomes from the test set.
        dev = {k: raw["diagnostic"][k] for k in SELECT}
        fitted, forecasts = train(raw["training_runs"], dev)
        rolls = {k: raw["diagnostic"][k] for k in cases()}
        for sample in [*dev.values(), *rolls.values()]:
            back, front = sample["extent_mm"]
            self.assertTrue(-468 < back < front < -32)
            self.assertTrue(0 < sample["mm"] < front - back)
        choices = actions(fitted, rolls)
        self.assertEqual(digest([fitted, forecasts, choices]), raw["freeze"])
        self.assertEqual(fitted, result["training"])
        self.assertEqual(forecasts, result["forecast"])
        for before, after in zip(choices, result["episodes"], strict=True):
            self.assertEqual(before, {k: after[k] for k in before})
            expected = before["arm"] == "always" or (
                before["arm"] == "value" and forecasts[before["cell"].split("-")[0]]["ask"]
            )
            self.assertEqual(before["read_mm"] is not None, expected)
            self.assertEqual(after["tests"], 1 + int(expected))
            self.assertAlmostEqual(after["cost"], 1.0 + 0.1 * expected)

    def test_recompute_registered_costs(self):
        path = STUDY / "harness/value.json"
        result = read(path)
        raw = read(STUDY / "harness/preflight.json")
        for arm in POLICIES:
            rows = [r for r in result["episodes"] if r["arm"] == arm]
            self.assertEqual(len({(r["cell"], r["seed"]) for r in rows}), 80)
            count = 0
            for item in rows:
                sim = raw["test_runs"][item["program"]][item["cell"]]
                w = sim["window"]
                success = False
                if sim["contained"]:
                    gap = 3.0 + w["last_range_mm"]
                    success = all(
                        406.151 + 31.32 + gap <= x <= 758.151 - 31.32 - gap and abs(y) <= 142 - gap
                        for x, y, _ in w["last_centres_mm"]
                    )
                self.assertEqual(item["success"], success)
                self.assertEqual(item["waste"], 1 - int(success))
                count += success
            readings = sum(r["read_mm"] is not None for r in rows)
            summary = result["main"][arm]
            self.assertEqual(count, summary["success"])
            self.assertEqual(80 + readings, summary["tests"])
            self.assertAlmostEqual(80 + readings / 10, summary["cost"])
            self.assertAlmostEqual(5 * count - summary["cost"], summary["utility"])


if __name__ == "__main__":
    unittest.main()
