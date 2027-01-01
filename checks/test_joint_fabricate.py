"""Public joint fixtures, tested from the filed programs rather than a hand-built template."""

import itertools
import json
import re
import unittest
from dataclasses import replace
from xml.etree import ElementTree

import numpy as np

from forge.io import ROOT, digest, read
from forge.joint.design import Program, initial
from forge.joint.fabricate import fabrication
from forge.joint.hardware import TOLERANCE
from forge.joint.task import Rig


def _centres(raw):
    lines = iter(raw.decode("ascii").splitlines())
    groups = list(zip(lines, lines, strict=True))
    assert groups[groups.index(("9", "$INSUNITS")) + 1] == ("70", "4")
    starts = [i for i, item in enumerate(groups) if item[0] == "0"]
    for i, j in itertools.pairwise(starts):
        if groups[i][1] == "POINT":
            attrs = dict(groups[i:j])
            assert attrs["8"] == "CENTRES" and float(attrs["30"]) == 0
            yield float(attrs["10"]), float(attrs["20"])


def _svg_mark(svg, kind):
    element = svg.find(f".//{{*}}line[@class='{kind}']")
    a, b, c, d = [float(element.attrib[k]) for k in ("x1", "y1", "x2", "y2")]
    return np.array([(a + c) / 2, -(b + d) / 2])


class Fabrication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.filed = read(ROOT / "study/joint/cell.json")
        cls.rig = Rig.parse(read(ROOT / "examples/joint/press.json"))
        cls.heavy = Program.restore(cls.filed["press"]["programs"]["0.31"])

    def test_all_filed_branches(self):
        for name, report in self.filed.items():
            rig = Rig.parse(read(ROOT / f"examples/joint/{name}.json"))
            for load, record in report["programs"].items():
                with self.subTest(name=name, load=load):
                    p = Program.restore(record)
                    files = fabrication(rig, p)
                    self.assertEqual(files, fabrication(rig, Program.restore(record)))
                    bill = json.loads(files["Inventory.json"])
                    self.assertEqual(bill["program_sha256"], digest(p.record()))
                    self.assertEqual(bill["parts_cost"], rig.price(p.eyes))
                    self.assertEqual(len(p.eyes), len(bill["stations"]))
                    self.assertEqual(
                        sum(r["take"] for r in bill["stock"]), 2 * len(p.eyes) + sum(e.raised for e in p.eyes)
                    )
                    for r in bill["stock"]:
                        self.assertEqual(r["take"] + r["remaining"], r["available"])
                        self.assertGreaterEqual(r["remaining"], 0)
                    for e, r in zip(p.eyes, bill["stations"], strict=True):
                        angles = np.linspace(*rig.envelope, 20001)
                        span = np.hypot(e.x - e.radius * np.sin(angles), e.y + e.radius * np.cos(angles))
                        np.testing.assert_allclose(
                            r["span_bounds_mm"], [min(span) - TOLERANCE, max(span) + TOLERANCE], atol=1.0e-5
                        )
                        self.assertLessEqual(r["peak_N"], rig.stock[e.code].rated)
                        self.assertIn(e.code, files["Assembly.md"].decode())
                    for name2, expected in [
                        ("Fixture", [(e.x, e.y) for e in p.eyes]),
                        ("Arm", [(0, -e.radius) for e in p.eyes]),
                    ]:
                        self.assertEqual(list(_centres(files[name2 + ".dxf"])), expected)
                        page = ElementTree.fromstring(files[name2 + ".svg"])
                        for k, dimension in enumerate(["width", "height"]):
                            self.assertEqual(
                                page.attrib[dimension], page.attrib["viewBox"].split()[k + 2] + "mm"
                            )
                        origin = _svg_mark(page, "DATUM")
                        for j, point in enumerate(expected, 1):
                            np.testing.assert_allclose(_svg_mark(page, f"EYE{j}") - origin, point, atol=1e-6)

    def test_stack_and_print_coordinates(self):
        out = fabrication(self.rig, self.heavy)
        inventory = json.loads(out["Inventory.json"])
        self.assertEqual([s["plane_mm"] for s in inventory["stations"]], [16, 30])
        self.assertEqual([s["moving_mass_g"] for s in inventory["stations"]], [2.5, 4.0])
        self.assertEqual(inventory["parts_cost"], 19)
        pdf = out["Templates.pdf"].decode("ascii")
        self.assertEqual(pdf.count("/Type /Page "), 5)
        self.assertEqual(pdf.count("2.8346456693 0 0 2.8346456693 0 0 cm"), 5)
        index = int(pdf.split("startxref\n")[1].splitlines()[0])
        self.assertTrue(pdf[index:].startswith("xref\n"))
        for obj, at in enumerate(re.findall(r"^(\d{10}) 00000 n ", pdf[index:], re.MULTILINE), 1):
            self.assertTrue(pdf[int(at) :].startswith(f"{obj} 0 obj\n"))
        # The first fixed eye on the upper-right tile lies 80 mm right
        # and 68 mm above its pivot. The arm page has no X offset.
        pages = pdf.split("stream\n")
        self.assertIn("98.000000 114.000000 m 104.000000 114.000000 l", pages[3])
        self.assertIn("102.000000 180.000000 m 108.000000 180.000000 l", pages[9])

    def test_omit_and_reject(self):
        empty = fabrication(self.rig, initial(self.rig))
        self.assertFalse(any(k.endswith((".svg", ".pdf", ".dxf")) for k in empty))
        self.assertEqual(json.loads(empty["Inventory.json"])["parts_cost"], 0)
        for delta in (
            {"kits": 1},
            {"cap_height": None},
            {"cap_height": 28},
            {"max_cost": 18},
            {"depth_mm": 35},
        ):
            with self.subTest(**delta), self.assertRaises(ValueError):
                fabrication(replace(self.rig, **delta), self.heavy)
        with self.assertRaises(ValueError):
            fabrication(self.rig, replace(self.heavy, eyes=self.heavy.eyes[::-1]))
        with self.assertRaises(ValueError):
            fabrication(self.rig, replace(self.heavy, command=self.heavy.command[:-1]))
