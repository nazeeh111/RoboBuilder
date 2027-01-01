"""Exercise the exact dry players, anonymous camera inputs and the distinction between tests and kits."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from checks.motion.approach_films import FILMS
from checks.motion.cause_select import DATA, first_data, physical
from forge.cause import motion, nominate
from forge.io import ROOT, read, sha
from forge.repair.chassis import HERE


class BuilderReview(unittest.TestCase):
    def test_no_nomination_from_a_gap_or_a_hybrid(self):
        pair = [[60, 145], [100, 146]]
        tracks = {m: [pair] * 84 for m in ("original", "search")}
        self.assertTrue(motion(tracks)["small_motion"])
        tracks["search"][5] = None
        self.assertIsNone(motion(tracks)["small_motion"])
        tracks["search"][5] = [[65, 145], [100, 146]]
        self.assertEqual(motion(tracks)["gaps"], [5])
        observed = physical()
        self.assertIsNone(observed["small_motion"])
        data = read(DATA)
        result = nominate(observed, first_data(data))
        self.assertFalse(result["install"])
        self.assertEqual(result["fits"], [])
        for panel in data.values():
            panel["runs"] = {"original/original": panel["runs"]["original/original"]}
        self.assertEqual(result, nominate(observed, first_data(data)))
        bad = first_data(data)
        bad["released"]["plain"]["other_build_passed"] = True
        with self.assertRaises(ValueError):
            nominate(observed, bad)

    def test_v_drives(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for frame in ("V88", "V96"):
                with ZipFile(ROOT / "builds/repair" / (frame + ".zip")) as z:
                    self.assertFalse(
                        any(
                            k.startswith(
                                ("programs/2250/", "programs/2400/", "programs/2500/", "programs/2700/")
                            )
                            for k in z.namelist()
                        )
                    )
                    for name in z.namelist():
                        self.assertTrue((root / frame / name).resolve().is_relative_to(root / frame))
                    z.extractall(root / frame)
            for frame in ("V88", "V96"):
                record = read(root / frame / "relocation.json")
                other = root / record["source"] / "design.json"
                destination = root / frame / "design.json"
                self.assertEqual(record["source_sha256"], sha(other))
                self.assertEqual(record["target_sha256"], sha(destination))
                self.assertEqual(len(record["changes"]), 11)
                self.assertEqual(len(read(root / frame / "paths.json")["placements"]), 31)
                body = read(other)
                moves = {item["part"]: item for item in record["changes"]}
                for piece in body["parts"]:
                    if piece["name"] in moves:
                        change = moves[piece["name"]]
                        self.assertEqual(piece["pos_mm"][0], change["from_x_mm"])
                        self.assertEqual(abs(change["from_x_mm"] - change["to_x_mm"]), 8)
                        piece["pos_mm"][0] = change["to_x_mm"]
                target = read(destination)
                for key in ("name", "description"):
                    body[key] = target[key]
                self.assertEqual(body, target)
            for name, obs in read(FILMS).items():
                frame = obs["case"].split("/")[-1]
                args = [
                    sys.executable,
                    "-B",
                    str(root / frame / "control.py"),
                    "--dry-run",
                    "--json",
                    "--video",
                    str(HERE / (name + "-SIM.mp4")),
                    "--points",
                    *map(str, (*obs["a"], *obs["b"])),
                ]
                first = obs["arm"] == "first"
                if first:
                    args.append("--first")
                r = json.loads(subprocess.check_output(args, timeout=100))
                self.assertEqual(r["observation"]["frame"], obs["frame"])
                self.assertIsNone(r["physical_pass"])
                self.assertEqual(r["program_ms"], 2750 if name == "steady-stock" else None)
                self.assertEqual("stop" in r, not first and obs["frame"] <= 18)
