"""Check that program edits cannot inherit or suppress an observed result."""

from __future__ import annotations

import unittest

from checks.reference_audit import run
from forge.catalog import evidence_for, seed_pool
from forge.evidence import REF, records
from forge.io import STUDY, read


class RecordedProgramTests(unittest.TestCase):
    def test_outside_gallery(self):
        for level, case, attempts in [(1, "wall-l1-opus", 3), (2, "wall-l2-astra", 2)]:
            pool = seed_pool({"bench": "wall", "level": level, "inventory": "upstream"}, True)
            row = next(x for x in pool if (x["source_evidence"] or {}).get("submission") == case)
            data = row["source_evidence"]
            self.assertIsNone(data["gallery_crossing"])
            self.assertFalse(data["recorded_crossing"])
            self.assertEqual(list(data["numbered_attempts"].values()), ["fail"] * attempts)
            self.assertIn("observed false pass", row["excluded"])

    def test_retiming_and_scope(self):
        r = records()["bumps-l1-opus"]
        file = REF / r["path"]
        obj = read(file)
        same = evidence_for("bumps_L1", {**obj, "name": "a different title"}, [])
        self.assertEqual(same["numbered_attempts"], {"0": "pass", "1": "pass", "2": "pass"})
        self.assertFalse(same["reproduced_acceptance"])
        self.assertIsNone(evidence_for("bumps_L2", obj, []))
        self.assertIsNone(evidence_for("bumps_L1", obj, ["new/spec.json"]))
        obj["motor_program"] = [{"t": 0.0, "motor": "all", "level": 1}]
        self.assertIsNone(evidence_for("bumps_L1", obj, []))
        same["numbered_attempts"].clear()
        self.assertEqual(len(evidence_for("bumps_L1", read(file), [])["numbered_attempts"]), 3)

    def test_robust_source_order(self):
        pool = seed_pool({"bench": "bumps", "level": 1, "inventory": "upstream"})
        evidence = pool[0]["source_evidence"]
        self.assertTrue(evidence["recorded_crossing"])
        self.assertNotIn("fail", evidence["numbered_attempts"].values())
        self.assertIsNot(evidence["reproduced_acceptance"], False)

    def test_public_repeat(self):
        study = run()
        self.assertEqual(study, read(STUDY / "reference/paired.json"))
        known = study["counts"]["available"]
        self.assertEqual(
            known["fresh"], {"known": 9, "accepted": 7, "false_passes": 1, "missed_crossings": 1, "errors": 2}
        )
        self.assertEqual(known["published"]["false_passes"], 2)
        self.assertEqual(study["counts"]["reserved"]["fresh"]["missed_crossings"], 1)


if __name__ == "__main__":
    unittest.main()
