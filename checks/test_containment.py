"""Test the stopping endpoint independently from first-crossing credit."""

from __future__ import annotations

import unittest
from copy import deepcopy

import numpy as np

from checks.containment import INITIAL, SELECT, accepted, measure, rank
from forge.io import STUDY, read


class ContainedStop(unittest.TestCase):
    def setUp(self):
        self.t = np.arange(1001) / 100
        # Front/rear separation 96 mm, on a 352 mm by 304 mm plateau.
        self.xyz = np.zeros((len(self.t), 4, 3))
        self.xyz[:, :, 0] = [0.598, 0.598, 0.502, 0.502]
        self.xyz[:, :, 1] = [0.05, -0.05, 0.05, -0.05]
        self.xyz[:, :, 2] = 0.2646
        self.brake = {"motor_f": 2.525, "motor_r": 2.525}

    def sample(self, goal=2.09):
        return measure(self.xyz, self.t, goal, 0.406151, 0.2336, self.brake)

    def test_edges_and_time(self):
        ref = self.sample()
        self.assertTrue(accepted({"crossed": True, "window": ref}))
        self.assertFalse(accepted({"crossed": False, "window": ref}))
        self.assertEqual(ref["samples"], 501)
        self.assertEqual(ref["start_s"], 2.09)
        self.assertEqual(ref["end_s"], 7.09)
        self.assertAlmostEqual(ref["final_edge_mm"], 95.849)
        self.assertIsNone(self.sample(5.01))
        self.assertIsNone(self.sample(None))
        self.t[332] = 3.33
        with self.assertRaisesRegex(ValueError, "gaps"):
            self.sample()

    def test_brief_excursion_absent_from_coarse_plot(self):
        safe = self.sample()
        for axis, value in ((0, 0.758152), (0, 0.40615), (1, -0.1521), (2, 0.25359)):
            old = self.xyz[391, 0, axis]
            self.xyz[391, 0, axis] = value
            m = self.sample()
            self.assertEqual(m["edge_10hz_mm"], safe["edge_10hz_mm"])
            self.assertEqual(m["first_support_violation_s"], 3.91)
            self.assertFalse(accepted({"crossed": True, "window": m}))
            self.xyz[391, 0, axis] = old

    def test_braking_and_drift(self):
        self.xyz[657, 3, 1] += 0.0031
        m = self.sample()
        self.assertFalse(accepted({"crossed": True, "window": m}))
        self.xyz[657, 3, 1] -= 0.0031
        self.brake.pop("motor_f")
        self.assertFalse(accepted({"crossed": True, "window": self.sample()}))
        self.brake["motor_f"] = 6.1
        self.assertFalse(accepted({"crossed": True, "window": self.sample()}))

    def test_priority_ignores_holdback(self):
        bank = read(STUDY / "decision-bank.json")
        good = {"crossed": True, "window": self.sample()}
        bad = {"crossed": True, "window": None}
        data = {k: {s: good for s in SELECT} for k in bank["controls"]}
        self.assertEqual(rank(data, bank)[0]["key"], INITIAL)
        data[INITIAL]["high"] = bad
        self.assertNotEqual(rank(data, bank)[0]["key"], INITIAL)
        partial = deepcopy(data)
        partial[INITIAL].pop("low")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            rank(partial, bank)

    def test_ledger_and_schedule(self):
        from checks.containment import validate
        from forge.landing import attachment, source
        from forge.package import PLANS

        ledger = source()
        winner = validate(ledger)
        self.assertEqual(winner, PLANS["ridge96"])
        self.assertEqual(INITIAL, PLANS["ridge96-prior"])
        for k, screen in ledger["screen"].items():
            key = screen["high"]["design_sha256"]
            details = attachment(key, "ramp_L1")
            self.assertEqual(details["summary"]["selected"], winner == k)
            self.assertIsNone(attachment(key, "ramp_L2"))
            self.assertTrue(all(r["crossed"] for r in screen.values()))
            self.assertEqual(screen["high"]["window"]["first_front_overrun_s"] is None, winner == k)
        self.assertIsNone(attachment("0" * 64, "ramp_L1"))
        self.assertEqual(sum(not r["contained"] for v in ledger["screen"].values() for r in v.values()), 14)
        changed = deepcopy(ledger)
        changed["verification"][winner]["fast_offset"]["design_sha256"] = screen["high"]["design_sha256"]
        with self.assertRaisesRegex(ValueError, "invalid outcome"):
            validate(changed)

    def test_stock_and_costed_priority(self):
        import tempfile
        from pathlib import Path

        from forge.design import Build
        from forge.io import ROOT
        from forge.package import PLANS
        from forge.search import screen

        with tempfile.TemporaryDirectory() as tmp:
            base = read(ROOT / "examples/task.json")
            task = {**base, "budget": 1, "scenarios": 2}
            for label, options in [
                ("full", task),
                ("skip", {**task, "exclude": [PLANS["ridge96"]]}),
                ("restricted", read(ROOT / "examples/limited.json")),
            ]:
                candidates = [Build("pair", 96, "8:24"), Build("pair", 112, "8:24")]
                r = screen(options, Path(tmp) / label, admitted=candidates)
                self.assertLessEqual(r["simulations"], options["budget"] * options["scenarios"])
                self.assertEqual(label == "full", r["choice"] == PLANS["ridge96"])
                if label == "restricted":
                    self.assertTrue(all(v["wheelbase_mm"] == 112 for v in r["candidates"]))

    def test_published_camera_artifact(self):
        from checks.camera_bundle import DEST, NAMES, inspect
        from forge.cameras import PIN
        from forge.io import digest

        raw = {k: (DEST / k).read_bytes() for k in NAMES | {"results.json"}}
        self.assertEqual(digest(inspect(raw)), PIN)
        raw["first-nominal-follow-SIM.mp4"] = raw["next-nominal-follow-SIM.mp4"]
        with self.assertRaisesRegex(ValueError, "camera mismatch"):
            inspect(raw)


if __name__ == "__main__":
    unittest.main()
