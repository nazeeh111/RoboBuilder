"""Exercise real decoder, timing, calibration, inventory and packet failure paths."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from forge.io import read, save
from forge.repair.kit import task
from forge.repair.passage import analyze, capture, read_rgb, resolve
from forge.repair.passage_pack import (
    audit,
    compare_decode,
    contents,
    demo_inputs,
    example,
    request,
    run,
)


class WheelCamera(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first, cls.cal = demo_inputs("launch")
        cls.next, cls.second = demo_inputs("watch")
        cls.miss, cls.failed = demo_inputs("miss")

    def test_two_endpoints(self):
        frames = read_rgb(self.next, 0)
        a = analyze(frames, self.second, "B88")
        self.assertEqual((a["ms"], a["sensitive"]), (2750, 0))
        changed = analyze(frames, {**self.second, "error_px": 3}, "B88")
        self.assertEqual(changed["status"], "remeasure")
        self.assertIsNone(changed["ms"])
        self.assertTrue(changed["recheck"])
        with self.assertRaises(ValueError):
            analyze(frames, {**self.second, "outcome": True}, "B88")
        with self.assertRaises(ValueError):
            analyze(frames, {**self.second, "a": [5, 1]}, "B88")
        damaged = deepcopy(a["trials"])
        damaged[1]["patches"].append(damaged[1]["patches"][-1])
        with self.assertRaises(ValueError):
            resolve(self.second, "B88", False, damaged)

    def test_decode(self):
        x = capture(self.first, self.cal, "B88")
        test = deepcopy(x)
        test["trials"][0]["patches"][0][0][0] -= 1
        self.assertEqual(compare_decode(x, test), 1)
        test["trials"][1]["event"]["frame"] += 1
        with self.assertRaises(ValueError):
            compare_decode(x, test)
        with self.assertRaises(ValueError):
            compare_decode(x, {**x, "sha256": "0" * 64})

    def test_recommendation(self):
        with tempfile.TemporaryDirectory() as t:
            home = Path(t) / "landing"
            d = example(home)
            self.assertEqual((d["action"], d["frame"], d["ms"], d["stock_holds"]), ("patch", "B88", 2750, 3))
            self.assertIsNone(d["physical_pass"])
            self.assertEqual(audit(home, self.first, self.next), d)
            runlog = subprocess.check_output([sys.executable, str(home / "control.py"), "--dry-run"])
            self.assertIn(b"2.750 s", runlog)
            with self.assertRaises(ValueError):
                audit(home, self.first, self.first)
            with self.assertRaises(ValueError):
                run(Path(t) / "copy", home / "before.json", self.first, self.cal, self.first, self.cal)
            program = read(home / "program.json")
            program["ir"][1]["t"] = 3.0
            save(home / "program.json", program)
            save(home / "manifest.json", {"dry_only": True, "files": contents(home)})
            with self.assertRaises(ValueError):
                audit(home)

    def test_stock(self):
        first = capture(self.miss, self.failed, "D112")
        for intact, rise, available, want in [
            (False, None, True, "inspect"),
            (True, None, True, "height"),
            (True, 196, True, "watch"),
            (True, 197, True, "height"),
            (True, 202, True, "height"),
            (True, 203, True, "wheel"),
            (True, 210, False, "stock"),
        ]:
            self.assertEqual(request("D112", first, rise, intact, available), want)
        with tempfile.TemporaryDirectory() as t:
            shelf = task()["inventory"]
            shelf["56145c01"] = 3
            folder = Path(t) / "small"
            decision = example(folder, "joint", rise=211, intact=True, stock=shelf)
            self.assertEqual(decision["action"], "stock")
            self.assertFalse((folder / "WHEELS.md").exists() or (folder / "program.json").exists())


if __name__ == "__main__":
    unittest.main()
