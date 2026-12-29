"""Ablate after-the-fact evidence without changing the recorded retry."""

from __future__ import annotations

import copy
import unittest
from collections import Counter

from checks.diagnosis import evaluate, explain
from forge.io import STUDY, read


class RetryEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = read(STUDY / "decision-bank.json")["prior"]
        cls.worlds = read(STUDY / "rescue/oracle.json")
        cls.primary = read(STUDY / "rescue/report.json")
        cls.saved = read(STUDY / "rescue/diagnosis.json")

    def test_identical_decision_with_different_unselected_result(self):
        key = "3/283"
        old = self.saved["mac"]["failures"][key]
        changed = copy.deepcopy(self.worlds)
        alternative = next(
            k for k in changed[key] if k not in {old["first"], old["selected"], old["without_sensor"]}
        )
        changed[key][alternative].update(passed=True, reason="pass")
        result = evaluate(self.primary, changed, self.bank)["failures"][key]
        self.assertEqual(result["hindsight"]["winning_programs"], [alternative])
        self.assertNotEqual(old["hindsight"], result["hindsight"])
        for field in old.keys() - {"hindsight"}:
            self.assertEqual(result[field], old[field])
        with self.assertRaisesRegex(ValueError, "unexpected hindsight"):
            explain(
                old["first"],
                {**old["visible"], "winning": alternative},
                self.bank,
                old["sensor"],
                old["signal"],
            )

    def test_correct_signal_can_remove_the_only_eligible_solution(self):
        mac = self.saved["mac"]
        self.assertEqual(mac["counts"]["futile_correct"], 11)
        case = mac["failures"]["4/283"]
        wins = set(case["hindsight"]["winning_programs"])
        self.assertTrue(case["hindsight"]["correct_reading"])
        self.assertEqual(wins.intersection(case["before"]), {"pair-112-8x24-d3"})
        self.assertFalse(wins.intersection(case["after"]))
        self.assertIn(self.saved["linux"]["failures"]["4/283"]["selected"], wins)

    def test_fabrication_and_sensor_costs_from_first_principles(self):
        paired = {}
        for row in self.primary["episodes"]:
            key = (row["bench"], row["seed"])
            if row["arm"] in ("guard", "guard_no_assay"):
                paired.setdefault(key, {})[row["arm"]] = row
        self.assertEqual(len(paired), 60)
        delta = Counter()
        for block in paired.values():
            a, b = block["guard"], block["guard_no_assay"]
            self.assertEqual(a["success"], b["success"])
            self.assertEqual(a["tries"][0], b["tries"][0])
            delta.update(
                chassis=a["chassis"] - b["chassis"],
                tests=len(a["tries"]) - len(b["tries"]),
                readings=a["requests"] - b["requests"],
                cost=a["cost"] - b["cost"],
            )
        self.assertEqual((delta["chassis"], delta["tests"], delta["readings"]), (11, -3, 27))
        self.assertAlmostEqual(delta["cost"], 0.8 * 11 - 0.2 * 3 + 0.1 * 27)


if __name__ == "__main__":
    unittest.main()
