"""Freeze follow-up identities, play order and the distinction between unknown and failed."""

import copy
import unittest

from checks.redesign import (
    HOME,
    compare,
    losses,
    prepare,
    reveal,
    run,
    scope,
    summarize,
)
from forge.io import digest, read
from forge.trials import source


class FollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = source()
        cls.media = read(HOME / "measurements.json")
        cls.forecasts = prepare(cls.index, cls.media["designs"])

    def test_public_inputs_and_real_outcomes(self):
        self.assertEqual(
            digest(self.media),
            "0f6a99322b52f1c4e89da242d6ced9c51a116aa38d98b1039103f90066246e5f",
        )
        result = run(self.media)
        self.assertEqual(result, read(HOME / "report.json"))
        self.assertEqual(result["all"], result["strict"])
        study = result["all"]["retry_vs_replace"]
        pair = study["observed"]
        self.assertEqual(
            (study["paired"], pair["retry_successes"], pair["replacement_successes"]),
            (7, 0, 6),
        )
        self.assertIsNone(pair["retry_tests_per_success"])
        self.assertEqual(study["all_case_bounds"]["replacement_successes"], [6, 8])
        self.assertEqual(pair["replacement_unsuccessful_geometries"], 8)
        both = {r["id"]: r for r in result["cases"]}
        self.assertIsNone(both["steps-l2-sol"]["first"])
        self.assertTrue(both["steps-l2-sol"]["any_pass"])
        self.assertIsNone(both["steps-l2-opus"]["any_pass"])
        self.assertFalse(both["steps-l1-opus"]["first"])
        self.assertIsNone(both["steps-l1-opus"]["any_pass"])

    def test_no_reveal(self):
        changed = copy.deepcopy(self.index)
        for d in changed["designs"].values():
            d["real_pass"] = "unavailable"
        for r in changed["trials"]:
            if r["use"] == "hardware_loop" or r.get("recorded_try") == 1:
                r["label"] = "unavailable"
        self.assertEqual(prepare(changed, self.media["designs"]), self.forecasts)
        with self.assertRaises(ValueError):
            reveal(changed, self.forecasts, self.media["takes"])

    def test_cannot_reassign_program_or_take(self):
        path = self.forecasts[0]["replacement"]
        bad = copy.deepcopy(self.index)
        bad["designs"][path]["original_sim_id"] = "wrong"
        with self.assertRaisesRegex(ValueError, "parent"):
            scope(bad)
        wrong = copy.deepcopy(self.media)
        wrong["designs"][path]["build"] = "wrong"
        with self.assertRaisesRegex(ValueError, "shape"):
            prepare(self.index, wrong["designs"])
        x, y = list(wrong["takes"])[:2]
        wrong["takes"][x] = wrong["takes"][y]
        with self.assertRaisesRegex(ValueError, "different take"):
            reveal(self.index, self.forecasts, wrong["takes"])

    def test_pair_missing_labels_across_policies(self):
        base = {**self.forecasts[0], "retry": False}
        cases = [{**base, "first": True}, {**base, "first": None}]
        a = summarize(cases, "first", losses)["all_case_bounds"]
        # Identical forecasts must have identical errors on every possible
        # assignment of the missing result, even when their scores vary.
        self.assertNotEqual(*a["pre"])
        self.assertEqual(a["decision_minus_pre"], [0, 0])
        b = summarize(cases, "first", compare)["all_case_bounds"]
        self.assertEqual(b["success_change"], [0.5, 1])
        self.assertEqual(b["replacement_tests_per_success"], [2, 4])


if __name__ == "__main__":
    unittest.main()
