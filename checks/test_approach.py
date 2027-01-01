"""Fail closed on timing edits and recompute the optical request, without grading a retry."""

from __future__ import annotations

import unittest

from checks.motion.approach_gate import BASE, FRAMES, GATE, menu, verify
from checks.motion.approach_test import belongs, inputs, jobs, plan, settings
from forge.io import read
from forge.repair.approach import attempts, request
from forge.repair.preload import Reader

SLOTS = (2750, 2850, 2900, 3000, 3050)


def event(f):
    return {
        "mode": "guard",
        "reason": "all observed",
        "frame": f,
        "events": 625,
        "windows": 625,
        "latest": f,
        "crossed": True,
    }


class Approach(unittest.TestCase):
    def test_clocks(self):
        for i in range(3, 24):
            observation = event(i)
            baseline = request(observation, SLOTS)
            t = request(observation, SLOTS, early=True)
            self.assertIn(baseline, SLOTS)
            self.assertGreaterEqual(t, (i + 1) * 125)
            self.assertEqual(t, 2250 if i <= 16 else 2400 if i == 17 else 2500 if i == 18 else baseline)
            for bad in (
                {"events": 624},
                {"crossed": False},
                {"latest": i - 1},
                {"reason": "dark background"},
            ):
                self.assertEqual(request({**observation, **bad}, SLOTS, early=True), BASE)
        with self.assertRaises(ValueError):
            request(event(24), SLOTS, early=True)
        with self.assertRaises(ValueError):
            request(event(16), (2400, 3050))
        self.assertEqual(attempts({**event(20), "mode": "first"}, SLOTS)["direct"], 2750)

    def test_inputs_and_stock(self):
        bank = read(GATE)
        verify(bank)
        cases = settings()
        self.assertEqual(len(cases), 144)
        self.assertEqual({i["frame"] for i in cases.values()}, set(FRAMES))
        self.assertEqual(len({i["height_mm"] for i in cases.values()}), 6)
        seen = {}
        for k, item in cases.items():
            key = k.rsplit("/", 1)[0]
            values = item["first"], item["retry"]
            self.assertEqual(seen.setdefault(key, values), values)
            for stage in ("first", "retry"):
                self.assertEqual(sum(belongs(stage, j, item) for j in jobs(stage)), 1)
        self.assertEqual(len(seen), 72)
        for item in plan(bank).values():
            for stage in ("first", "retry"):
                args = inputs(item, stage, menu(bank, item["frame"]))
                self.assertEqual(set(args), {"camera", "mode", "times"})
                self.assertEqual(set(args["camera"]), {"span_mm", "a", "b"})
                reader = Reader(args["camera"], args["times"], args["mode"])
                self.assertEqual(reader.push(bytes(len(reader.locations)))["ms"], BASE)
