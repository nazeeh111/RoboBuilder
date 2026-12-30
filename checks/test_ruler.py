"""The inspection desk never receives a blinded restart outcome."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from forge.io import ROOT, read, save
from forge.repair.ruler import advise, audit, catalogue, files


class DrawingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = catalogue()

    def test_height_alternatives(self):
        r = advise(self.data, "J96", 439, trigger=16)
        self.assertEqual(r["fits"], ["180", "200"])
        self.assertIsNone(r["time_ms"])
        self.assertEqual(advise(self.data, "J96", 439, 147, trigger=16)["time_ms"], 2250)
        self.assertEqual(advise(self.data, "J96", 439, 160, trigger=16)["time_ms"], 2400)
        self.assertEqual(advise(self.data, "G104", 406.17, 232, 2, 16)["status"], "ambiguous")
        self.assertEqual(advise(self.data, "G104", 406.17, 232, 1, 16)["status"], "outside")
        self.assertEqual(advise(self.data, "G104", 431, trigger=16)["status"], "rise")

    def test_clock(self):
        r = advise(self.data, "J96", 439, 147, 1, 17, 1)
        self.assertEqual(r["status"], "uncertain")
        self.assertEqual(r["tested_ms"], [2250, 2250, 2400])
        self.assertIsNone(r["time_ms"])
        self.assertEqual(advise(self.data, "G104", 431, 176)["status"], "signal")
        self.assertEqual(advise(self.data, "G104", 431, 176, 1, 23)["status"], "late")
        with self.assertRaises(ValueError):
            advise(self.data, "J96", 431, 176, 1, True)
        with self.assertRaises(ValueError):
            advise(self.data, "G104", float("nan"))
        with self.assertRaises(ValueError):
            advise(self.data, "G104", 439, 147, 1, 32)

    def test_conditional_approval(self):
        r = advise(self.data, "J96", 439, 147, 1, 16)
        self.assertFalse(r["stock_crossed"])
        self.assertFalse(r["stock_held"])
        self.assertIsNone(r["physical_success"])
        self.assertTrue(r["dry_only"])
        for frame in ("G104", "J96"):
            for s, c in self.data["courses"].items():
                allowed = c["frames"][frame]["held"]
                for event in range(32):
                    v = advise(self.data, frame, c["crest_mm"], c["rise_mm"], 0, event)
                    self.assertEqual(v["fits"], [s])
                    self.assertEqual(
                        v["time_ms"], min((t for t in allowed if t >= 125 * (event + 1)), default=None)
                    )

    @unittest.skipUnless(shutil.which("node"), "install Node to compare JavaScript")
    def test_browser_agreement(self):
        cases = []
        for frame in ("G104", "J96"):
            for c in self.data["courses"].values():
                for uncertainty in (0, 1, 2, 3):
                    for event in [None, *range(32)]:
                        cases.append(
                            advise(self.data, frame, c["crest_mm"], c["rise_mm"], 1, event, uncertainty)
                        )
            for crest in (399, 406.15, 422.539, 439):
                for err in (0, 1, 2, 8, 25):
                    cases.append(advise(self.data, frame, crest, None, err, 16))
        script = """const {drawingDecision}=require('./forge/viewer/repair/ruler.js');
            const [data,inputs]=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
            process.stdout.write(JSON.stringify(inputs.map(v=>drawingDecision(data,v))));"""
        payload = json.dumps([self.data, [r["input"] for r in cases]]).encode()
        result = subprocess.run(
            ["node", "-e", script], cwd=ROOT, input=payload, check=True, capture_output=True, timeout=120
        )
        self.assertEqual(json.loads(result.stdout), cases)
        print("Drawing policy agreement", len(cases))

    def test_rebuild_and_tamper(self):
        data = catalogue(packets=("J96",))
        for trigger in (16, 23):
            with self.subTest(trigger=trigger), tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp)
                result = advise(data, "J96", 439, 147, 1, trigger)
                for n, v in files(data, result).items():
                    p = dest / n
                    p.parent.mkdir(exist_ok=True)
                    p.write_text(v)
                self.assertEqual(audit(dest), result)
                self.assertEqual((dest / "comparison").exists(), trigger == 16)
                self.assertEqual(len(read(dest / "paths.json")["placements"]), 31)
                decision = read(dest / "decision.json")
                decision["stock_crossed"] = True
                save(dest / "decision.json", decision)
                with self.assertRaises(ValueError):
                    audit(dest)
