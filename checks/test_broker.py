"""Cross feedback must refer to the precise input that earned the decision."""

from __future__ import annotations

import copy
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from checks.broker_replay import library, recorded, verified_cases
from forge.io import STUDY, read


class NativeDecisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        _, cls.prior = library(cls.root)
        cls.records = recorded()

    def test_original_submissions(self):
        cases = verified_cases(self.records, self.root, self.prior)
        self.assertEqual(cases, self.prior)
        self.assertEqual(Counter(v["failure"] for v in cases.values()), {None: 12, "stuck": 4})
        self.assertEqual(sum(v["charged"] for v in self.records.values()), 16)
        self.assertEqual(sum(len(v["nudges"]) for v in self.records.values()), 24)
        self.assertEqual(len({h for v in self.records.values() for h in v["sheets"].values()}), 32)

    def test_two_independent_renderings(self):
        for old in read(STUDY / "harness/results.json")["nominal"].values():
            new = self.records[old["variant"]]
            self.assertEqual(old["design_sha256"], new["sha256"])
            self.assertEqual(old["plain_time_s"], new["s"])
            self.assertEqual({k: v["contact_sheet_sha256"] for k, v in old["views"].items()}, new["sheets"])

    def test_charges_and_nudges_cannot_be_reassigned(self):
        key = "pair-96-8x24-d0"
        bad = "pair-112-12x20-d7"
        for name, field, value in (
            (key, "nudges", {}),
            (key, "charged", 0),
            (key, "sheets", {}),
            (key, "sha256", self.records[bad]["sha256"]),
            (bad, "passed", True),
            (bad, "failure", None),
            (bad, "course", self.records[bad]["sha256"]),
        ):
            with self.subTest(key=name, field=field):
                table = copy.deepcopy(self.records)
                table[name][field] = value
                with self.assertRaises(ValueError):
                    verified_cases(table, self.root, self.prior)


if __name__ == "__main__":
    unittest.main()
