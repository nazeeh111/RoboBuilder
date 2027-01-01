"""Exercise drawing ambiguity, part constraints and exact schedule reuse without the challenge file."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from checks.motion.commission_screen import TASK, choices, replay
from forge.io import read, save
from forge.repair.commission import decide, task_plan
from forge.repair.commission_pack import audit, build
from forge.repair.passage_pack import contents
from forge.repair.preload_pack import fail_if_changed


def job(rise=None):
    t = read(TASK)
    t["drawing"]["rise_mm"] = rise
    return t


class Commission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.screens = replay()
        cls.initial = task_plan(job())

    def test_first_measurement(self):
        r = decide(job(), self.initial, self.screens)
        self.assertEqual(r["action"], "measure")
        self.assertEqual(r["measurement"]["axis"], "rise")
        self.assertEqual(
            r["measurement"]["ranges_mm"],
            {"224": [176.2, 182.2], "278": [214.6, 220.6], "306": [233.8, 239.8]},
        )
        self.assertEqual(choices(self.screens)["choices"]["278/306"]["selected"], "P88/camera")
        for rise, want in (
            (179, None),
            (214.6, "P88/early"),
            (218, "P88/early"),
            (233.8, "P88/camera"),
            (239.8, "P88/camera"),
        ):
            request = job(rise)
            self.assertEqual(decide(request, task_plan(request), self.screens)["selected"], want)

    def test_constraints(self):
        for change in ({"budget": 53}, {"max_parts": 30}, {"inventory": {}}, {"max_mass_g": 383}):
            d = task_plan({**job(), **change})
            self.assertEqual(d["action"], "stop")
            self.assertIsNone(d["selected"])
        self.assertEqual(task_plan(job(185))["action"], "stop")
        p = job()
        for grade in ([19.25], [1], [200], [21, 21], [], ["20"]):
            p["drawing"]["nominal_deg"] = grade
            with self.assertRaises(ValueError):
                task_plan(p)
        with self.assertRaises(ValueError):
            task_plan(job(), "f" * 64)
        with self.assertRaises(ValueError):
            task_plan({**job(), "outcome": "held"})
        with self.assertRaises(ValueError):
            task_plan(job(float("nan")))

    def test_installed(self):
        p = job(218)
        h = self.initial["parts"]["P96"]["source_sha256"]
        result = decide(p, task_plan(p, h), self.screens)
        self.assertEqual(result["selected"], "P96/camera")
        self.assertIsNone(result["physical_pass"])
        self.assertNotIn("challenge", result)

    def test_no_private_proposal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = build({**job(), "inventory": {"32020c01": 3}}, root / "stop")
            self.assertEqual(d["action"], "stop")
            self.assertEqual(d["parts"]["P96"]["missing"]["32020c01"], 1)
            self.assertFalse((root / "stop/kit").exists())
            self.assertEqual(audit(root / "stop"), d)
            a = job()
            a["drawing"]["nominal_deg"] = [28.4]
            with self.assertRaisesRegex(ValueError, "--simulate"):
                build(a, root / "unseen")
            self.assertFalse((root / "unseen").exists())

    def test_program_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "case"
            d = build(job(218), folder, archive=Path(tmp) / "complete.zip")
            self.assertEqual(d["selected"], "P88/early")
            self.assertEqual(audit(folder), d)
            kit = folder / "kit"
            fail_if_changed(kit)
            output = subprocess.check_output([sys.executable, str(kit / "control.py"), "--dry-run"])
            self.assertIn(b"2.750 s", output)
            self.assertNotIn(b"3.050 s", output)
            p = folder / "decision.json"
            save(p, {**read(p), "selected": "P96/keep"})
            save(
                folder / "manifest.json", {"dry_only": True, "physical_pass": None, "files": contents(folder)}
            )
            with self.assertRaises(ValueError):
                audit(folder)


if __name__ == "__main__":
    unittest.main()
