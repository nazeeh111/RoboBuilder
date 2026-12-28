import copy
from pathlib import Path
import tempfile
import unittest

from forge.io import ROOT, STUDY, read
from forge.tracker import centroids, timing
from forge.rescue import decide, bin_reading
from forge.loop import guarded_action
from forge.catalog import seed_pool
from forge.package import named, verify, motor_test
from forge.evidence import dataset, SITE
from forge.coder import Generator


class Extensions(unittest.TestCase):
    def test_evidence_origin(self):
        ix = read(STUDY / "media.json")
        self.assertEqual(SITE, ix["source"])
        clips = {k["sha256"] for k in ix["media"]}
        self.assertEqual(len(ix["media"]), 237)
        for split in ("development", "reserved"):
            for r in dataset(split)[0]:
                self.assertTrue({r["sim_sha256"], r["real_sha256"]} <= clips)
        self.assertTrue(
            set(
                read(STUDY / "motion-development.json")["observations"]["rope-l1-sonnet"][
                    "historical_redesign"
                ]["sha256"].values()
            )
            <= clips
        )

    def test_ambiguous_footage(self):
        import numpy as np

        images = np.zeros((15, 180, 320, 3), dtype=np.uint8)
        for i, im in enumerate(images):
            im[88:96, 10 * i : 10 * i + 10, 0] = 200
        normal = centroids(images)
        cal = dict(go_s=0, direction="right", x_200_fraction=0.30)
        self.assertEqual(timing(normal, cal)["approach_frame"], 10)
        images[:, 55:64, 222:231, 0] = 200
        self.assertTrue(timing(centroids(images), cal)["flags"])
        self.assertIsNone(timing([None] * 100, cal)["approach_frame"])

    def test_guard(self):
        ids = read(STUDY / "decision-bank.json")
        motion = {"camera": "blocked", "approach_frame": 80, "grip": None, "motor_scale": None}
        first = "pair-96-8x24-d4"
        a = decide(sorted(ids["controls"]), first, motion, ids["prior"])
        self.assertGreater(a["support"], 1)
        self.assertNotIn(first, a["choices"])
        self.assertEqual(bin_reading("grip", 0.68), "low")
        with self.assertRaises(ValueError):
            bin_reading("grip", float("nan"))
        self.assertIn(
            guarded_action(ids["controls"], ids["prior"], first, motion)["action"],
            ("stop", "measure", "revise", "correct_and_reprogram"),
        )
        empty = copy.deepcopy(ids["prior"])
        for worlds in empty.values():
            worlds[first]["passed"] = True
        self.assertEqual(decide(ids["controls"], first, motion, empty)["action"], "unknown")

    def test_print_and_wiring(self):
        import subprocess, sys

        with tempfile.TemporaryDirectory() as folder:
            kit = Path(folder) / "kit"
            meta = named("star8", kit, Path(folder) / "compile")
            self.assertTrue(meta["dry_only"] and meta["print_required"])
            self.assertEqual(verify(kit)["task"], "steps_L3")
            self.assertIn("C 1 -5 0", motor_test(kit))
            self.assertEqual(
                read(kit / "print/inspection.json"),
                read(STUDY / "printed-verdict.json")["verdicts"]["star8"]["print"],
            )
            checks = read(kit / "checks.json")
            self.assertEqual(checks["mechanical"]["receiver_power"]["receiver"]["box"], "ballast")
            self.assertIn("ballast", (kit / "ASSEMBLY.md").read_text())
            result = subprocess.run(
                [
                    sys.executable,
                    str(kit / "control.py"),
                    "--arm",
                    meta["design_sha256"][:12],
                    "--port",
                    "invalid",
                ],
                input="",
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("dry run only", result.stderr)

    def test_cap_and_rules(self):
        task = read(ROOT / "examples/wall.json")
        none = seed_pool({**task, "inventory": {}})
        self.assertTrue(none and all(r["excluded"] for r in none))
        self.assertTrue(any(not r["excluded"] for r in seed_pool(task)))
        stairs = read(ROOT / "examples/stairs.json")
        self.assertFalse(any(r["printed"] and not r["excluded"] for r in seed_pool(stairs)))
        self.assertTrue(any(r["printed"] and not r["excluded"] for r in seed_pool(stairs, True)))
        with self.assertRaises(ValueError):
            Generator({}).emit([], {"any": 1}, 117)


if __name__ == "__main__":
    unittest.main()
