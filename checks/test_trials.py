"""Public-table regressions are separate from development and primary gallery scoring."""

from __future__ import annotations

import copy
import unittest
from unittest.mock import patch

from forge.evidence import records
from forge.io import STUDY, read
from forge.loop import trial_contract
from forge.trials import binding, describe_attempts, joined, source


class TrialChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.log = source()
        cls.first, cls.followup, cls.excluded = joined(cls.log)
        cls.rope = cls.first["rope-l1-sonnet"]
        cls.attempts = [x for x in cls.log["trials"] if x.get("path") == cls.rope["path"]]

    def test_identity(self):
        self.assertEqual(len(self.first), 67)
        self.assertEqual(len(self.followup), 19)
        self.assertEqual(len(self.excluded), 1)
        self.assertEqual(self.rope["match"], "byte")
        self.assertEqual(self.rope["tries"], {"0": "fail", "1": "fail", "2": "fail"})
        next_run = [r for r in self.followup.values() if r["original"] == "rope-l1-sonnet"]
        self.assertEqual(len(next_run), 1)
        self.assertTrue(next_run[0]["changed"]["hardware"] and next_run[0]["changed"]["commands"])
        self.assertEqual(next_run[0]["tries"], {"0": "pass", "1": "pass", "2": "pass"})
        info = self.log["designs"][self.rope["path"]]
        for key in ("physical", "commands", "cross_time_s", "print_count"):
            self.assertIsNone(binding(records()["rope-l1-sonnet"], {**info, key: "changed"}))

    def test_no_inference_from_missing(self):
        report = describe_attempts(self.attempts[1:])
        self.assertIsNone(report["first"])
        self.assertFalse(report["any_pass"])
        unknown = describe_attempts([{**self.attempts[0], "label": None}, self.attempts[-1]])
        self.assertIsNone(unknown["first"])
        self.assertIsNone(unknown["any_pass"])
        self.assertFalse(unknown["all_pass"])
        with self.assertRaises(ValueError):
            describe_attempts([{**self.attempts[0], "label": "probably"}])
        with self.assertRaises(ValueError):
            describe_attempts([self.attempts[0], {**self.attempts[0], "recorded_try": 2}])
        with self.assertRaises(ValueError):
            describe_attempts([self.attempts[0], {**self.attempts[0], "clip": "different"}])

    def test_quarantine(self):
        bad = copy.deepcopy(self.log)
        next(r for r in bad["trials"] if r.get("path") == self.rope["path"])["sim"] = "unmatched"
        initial, _, rejected = joined(bad)
        self.assertNotIn("rope-l1-sonnet", initial)
        self.assertIn(self.rope["path"], rejected)
        bad = copy.deepcopy(self.log)
        next(r for r in bad["trials"] if r["use"] == "hardware_loop")["clip"] = self.attempts[0]["clip"]
        with self.assertRaisesRegex(ValueError, "reuse"):
            joined(bad)

    def test_exposure(self):
        self.assertEqual(sum(v["early_overlap"] for v in self.first.values()), 21)
        held = {k: v for k, v in self.first.items() if v["split"] == "reserved"}
        self.assertEqual(
            {k for k, v in held.items() if v["early_overlap"]},
            {"bridge-l1-sonnet", "seesaw-l1-astra", "seesaw-l1-sol"},
        )
        self.assertEqual(len(held), 29)
        self.assertEqual(sum(v["first"] == "pass" for v in held.values()), 17)
        self.assertEqual(sum(v["gallery"] and v["first"] == "fail" for v in held.values()), 3)

    def test_no_recycling(self):
        ids = [
            next(r["clip"] for r in self.log["trials"] if r["use"] == arm and r["clip"])
            for arm in ("benchmark", "hardware_loop", "round1", "all_in_one")
        ]
        ids += [read(STUDY / "media.json")["media"][0]["sha256"]]
        for clip in ids:
            with patch("forge.loop.verify", return_value={}), patch("forge.loop.sha", return_value=clip):
                with self.assertRaisesRegex(ValueError, "previously published"):
                    trial_contract("new", "different-name.mp4")


if __name__ == "__main__":
    unittest.main()
