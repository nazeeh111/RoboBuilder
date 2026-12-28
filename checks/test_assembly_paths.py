"""A valid final pose does not prove an installable sequence."""

from __future__ import annotations

from copy import deepcopy
import unittest

import numpy as np
from robobuilder.core.design import Design, place
from robobuilder.core.mechanisms import chain_geoms

from forge.assembly import sequence
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, read, sha
from forge.rope import DESIGN, verified_source
from forge.routes import hinges, diagram


class AssemblyPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.input = ROOT / "examples/pair.json"
        cls.task = read(ROOT / "examples/task.json")
        cls.steps = sequence(read(cls.input), "pair", inspect(cls.input, cls.task))

    def test_order_and_seated_exceptions(self):
        moves = screen(self.input, self.steps)["placements"]
        self.assertEqual(len(moves), 29)
        self.assertEqual([m["part"] for m in moves], [n for step in self.steps for n in step["parts"]])
        for m in moves:
            self.assertEqual(sum(i != 0 for i in m["offset_mm"]), 1)
        by_name = {m["part"]: m for m in moves}
        self.assertEqual(by_name["shaft_f"]["seated_mates"]["row_f"], "through-hole")
        self.assertEqual(by_name["gear_f"]["seated_mates"]["pinion_f"], "tooth mesh")
        self.assertTrue(by_name["wheel_fl"]["offset_mm"][1] > 0)
        self.assertTrue(by_name["wheel_fr"]["offset_mm"][1] < 0)

    def test_bad_sequence_is_blocked(self):
        wrong = deepcopy(self.steps)
        wrong[4]["parts"].remove("gear_f")
        wrong[5]["parts"].append("gear_f")
        with self.assertRaisesRegex(ValueError, "blocked insertion of gear_f from right by wheel_fr"):
            screen(self.input, wrong)
        wrong[5]["parts"].pop()
        with self.assertRaisesRegex(ValueError, "incomplete insertion order"):
            screen(self.input, wrong)

    def test_climber_source_and_chain_routes(self):
        lineage = verified_source()
        self.assertEqual(lineage["redesign"]["design_sha256"], sha(DESIGN))
        self.assertEqual(lineage["original"]["loops"], 3)
        self.assertEqual(lineage["redesign"]["loops"], 2)
        self.assertEqual([r["crossed"] for r in lineage["redesign"]["trials"]], [True] * 3)
        data = read(DESIGN)
        design = Design.load(str(DESIGN))
        placed = place(design)
        seq = sequence(data, "rope", inspect(DESIGN, read(ROOT / "examples/rope.json")))
        self.assertEqual(len(seq), 13)
        self.assertEqual(sum(len(r["parts"]) for r in seq), 110)
        self.assertEqual(sum(len(r["joins"]) for r in seq), len(data["connections"]))
        for g in chain_geoms(design, placed):
            p = hinges(g)
            self.assertEqual(p.shape, (33, 3))
            lengths = np.linalg.norm(np.roll(p, -1, axis=0) - p, axis=1)
            self.assertTrue(all(6.2 < x < 6.5 for x in lengths))
            self.assertAlmostEqual(np.ptp(p @ g.axis), 0)
            self.assertAlmostEqual(g.slack_mm, -1.6, delta=0.002)
        self.assertEqual([g["links"] for g in diagram(design, placed)], [33, 33])


if __name__ == "__main__":
    unittest.main()
