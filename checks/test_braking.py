"""The exported dry brake controller, exact hardware binding and raw image interface."""

import copy
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from checks.motion.online import Reader, calibration
from checks.motion.stream_check import audit, verify_actions
from forge.io import ROOT, read, save, sha
from forge.repair import event
from forge.repair.chassis import HERE
from forge.repair.identify import bind
from forge.repair.kit import construct


class VisualBrake(unittest.TestCase):
    def test_frame_only_reader(self):
        reader = Reader(calibration())
        self.addCleanup(reader.close)
        picture = np.zeros((180, 320, 3), dtype=np.uint8)
        picture[45:51, 72:78, 0] = 240
        self.assertEqual(reader.push(picture), {"x": -21, "event": None})
        picture[45:51, 192:198, 0] = 240
        self.assertEqual(
            reader.push(picture)["event"], {"reason": "invalid marker", "frame": 1, "brake_ms": None}
        )

    def test_two_videos_same_trigger(self):
        result = audit()
        self.assertEqual(result["files"]["nominal"]["event"], result["files"]["timer"]["event"])
        self.assertTrue(result["files"]["nominal"]["held"])
        self.assertFalse(result["files"]["timer"]["held"])
        wrong = read(HERE / "online.json")
        wrong["trials"]["nominal"]["x"].append(10)
        with self.assertRaises(ValueError):
            verify_actions(wrong)

    def test_all_twelve_slots_and_packaged_player(self):
        movie = HERE / "nominal-SIM.mp4"
        setup = read(ROOT / "examples/axle-camera.json")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            folder = base / "kit"
            clip = event.read_clip(movie, setup)
            info = event.build(folder, base / "kit.zip", observation=clip)
            self.assertIsNone(info["physical_pass"])
            self.assertEqual(len(info["branches_ms"]), 12)
            self.assertEqual(info, event.verify(folder))
            self.assertEqual(read(folder / "observation.json")["event"]["brake_ms"], 3000)
            with ZipFile(base / "kit.zip") as z:
                self.assertNotIn("serial", z.read("latch.py").decode())
                self.assertTrue(all(not k.endswith(".mp4") for k in z.namelist()))
            q = folder / "branches/3500/program.json"
            t = read(q)
            t["ir"][-1]["t"] = 2.79
            save(q, t)
            info["files"]["branches/3500/program.json"] = sha(q)
            save(folder / "manifest.json", info)
            with self.assertRaises(ValueError):
                event.verify(folder)
        for k, v in (("marker", "com"), ("gap_mm", 0), ("first", "wrong")):
            with self.assertRaises(ValueError):
                event.read_clip(movie, {**setup, k: v})

    def test_match_original_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, source = construct(event.BASE, Path(tmp))
            original = read(ROOT / "examples/repair.json")
            unnamed = copy.deepcopy(original)
            unnamed.pop("first")
            self.assertEqual(bind(source, unnamed), original)
            self.assertEqual(bind(source.parent, original), original)
            with self.assertRaises(ValueError):
                bind(source, {**original, "first": "pair-96-8x24-d4"})
            with source.open("a") as f:
                f.write(" ")
            with self.assertRaises(ValueError):
                bind(source, original)
