"""Fixture-only accounting tests. No generated capture is accepted by the field importer."""

from __future__ import annotations

import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from forge.coder import MODEL
from forge.io import ROOT, read, save
from forge.lab import MARK
from forge.pilot import ARMS, allocate, analyze, audit, register, validate_calls, within


class Pilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base = Path(cls.temp.name)
        cls.config = read(ROOT / "examples/pilot.json")
        for k in ("Ridge96", "Ridge112", "RopeRetest"):
            with ZipFile(ROOT / "builds" / (k + ".zip")) as archive:
                archive.extractall(cls.base / k)
        cls.digest = register(cls.base / "Ridge96", cls.config, cls.base / "example")
        cls.plan = read(cls.base / "example" / "protocol.json")

    def test_allocation_and_missing(self):
        p = self.plan
        self.assertEqual(len(p["slots"]), 8)
        for setup in self.config["setups"]:
            group = [s for s in p["slots"] if s["setup"] == setup["id"]]
            self.assertCountEqual([s["arm"] for s in group], ARMS)
            self.assertEqual(len({s["seed"] for s in group}), 1)
        self.assertEqual(p, allocate(self.config, p["initial"]))
        with self.assertRaisesRegex(ValueError, "development"):
            allocate({**self.config, "development_families": ["A"]}, p["initial"])
        with self.assertRaisesRegex(ValueError, "registration"):
            register(self.base / "Ridge96", self.config, self.base / "example")
        with self.assertRaisesRegex(ValueError, "registration drift"):
            audit(self.base / "example", "different")
        report = audit(self.base / "example", self.digest)
        self.assertIsNone(report["comparisons"])
        for row in report["summary"].values():
            self.assertEqual(row["pending"], 2)
            self.assertEqual(row["success_share_bounds"], [0, 1])
            self.assertIsNone(row["cost_per_confirmed_success"])
        with self.assertRaisesRegex(ValueError, "stock ramp"):
            register(self.base / "RopeRetest", self.config, self.base / "dry")
        with self.assertRaisesRegex(ValueError, "outside"):
            within(self.base / "example", "../Ridge96")

    def test_lost_and_failed_assemblies(self):
        folder = self.base / "loss"
        sig = register(self.base / "Ridge96", {**self.config, "example": False}, folder)
        with ZipFile(ROOT / "builds/Ridge96.zip") as z:
            z.extractall(folder / "kit")
        entries = read(folder / "returns.json")
        first, second = read(folder / "protocol.json")["slots"][:2]
        missing = {
            "kind": "lost",
            "kit": "kit",
            "chassis": "A",
            "clip": None,
            "record": None,
            "contained": None,
        }
        entries[first["code"]] = receipt(first, missing)
        entries[second["code"]] = receipt(second, {**missing, "kind": "assembly_failed", "chassis": "B"})
        entries[second["code"]]["cost"] = self.config["cost_limit"] + 1
        save(folder / "returns.json", entries)
        report = audit(folder, sig)
        self.assertEqual(report["budget_exceptions"], [second["code"]])
        lost = report["summary"][first["arm"]]
        self.assertEqual(lost["attempts"], 1)
        self.assertEqual(lost["false_pass_share_bounds_launched"], [0, 1])
        self.assertEqual(lost["unsuccessful_chassis_bounds_returned"], [0, 1])
        failed = report["summary"][second["arm"]]
        self.assertEqual(failed["failed_assemblies"], 1)
        self.assertEqual(failed["attempts"], 0)
        self.assertEqual(failed["unsuccessful_chassis_bounds_returned"], [1, 1])
        self.assertIsNone(report["comparisons"])

    def test_typed_limits(self):
        first = self.plan["initial"]["design"]
        slot = self.plan["slots"][0]
        msg = {"model_sha256": MODEL, "seed": slot["seed"], "calls": []}
        with self.assertRaisesRegex(ValueError, "unlogged"):
            validate_calls(slot, msg, [first, "f" * 64])
        call = {"prompt_tokens": 672, "generated_tokens": 96, "design_sha256": "f" * 64}
        msg["calls"] = [call]
        validate_calls(slot, msg, [first, "f" * 64])
        for change in (
            {"seed": -1},
            {"model_sha256": "other"},
            {"calls": [call] * 4},
            {"calls": [{**call, "prompt_tokens": 673}]},
            {"calls": [{**call, "generated_tokens": 97}]},
        ):
            with self.assertRaises(ValueError):
                validate_calls(slot, {**msg, **change}, [first])

    def test_reject_marked_media_with_a_real_kit(self):
        # The detector runs before any outcome is supplied. The byte marker is sufficient.
        target = self.base / "marked"
        config = {**self.config, "example": False}
        sig = register(self.base / "Ridge96", config, target)
        with ZipFile(ROOT / "builds/Ridge96.zip") as z:
            z.extractall(target / "kit")
        slot = read(target / "protocol.json")["slots"][0]
        (target / "marked.mp4").write_bytes(MARK.encode())
        save(target / "unknown.json", {})
        event = {
            "kind": "trial",
            "kit": "kit",
            "chassis": "A",
            "clip": "marked.mp4",
            "record": "unknown.json",
            "contained": None,
        }
        entries = read(target / "returns.json")
        entries[slot["code"]] = receipt(slot, event)
        save(target / "returns.json", entries)
        with self.assertRaisesRegex(ValueError, "synthetic lab video"):
            audit(target, sig)

    def test_costs_waste_and_blind_scores(self):
        # Synthetic ledger at an isolated accounting boundary. The only
        # nonmocked media path in this module explicitly expects rejection.
        folder = self.base / "accounting"
        sig = register(self.base / "Ridge96", {**self.config, "example": False}, folder)
        plan = read(folder / "protocol.json")
        entries, grades = read(folder / "returns.json"), read(folder / "observer.json")
        for slot in plan["slots"]:
            key = slot["code"]
            first = {
                "kind": "trial",
                "kit": "kit",
                "chassis": key,
                "clip": key + ".mp4",
                "record": key + ".json",
                "contained": False,
            }
            clip = str(key) * 5 + "1234"
            save(
                folder / first["record"],
                {
                    "trial_id": key,
                    "clip_sha256": clip,
                    "motor_scale": None,
                    "grip": None,
                    "result": "fail",
                    "new_capture": True,
                    "operator_reviewed": True,
                },
            )
            entries[key] = receipt(slot, first)
            grades[key][0] = {"clip_sha256": clip, "crossing": False, "contained": False}
            if slot["arm"] == "agreement":
                alt = first | {
                    "clip": "next-" + key + ".mp4",
                    "record": "next-" + key + ".json",
                    "contained": True,
                }
                second = "next-" + key
                second_clip = clip[::-1]
                save(
                    folder / alt["record"],
                    {
                        "trial_id": second,
                        "clip_sha256": second_clip,
                        "motor_scale": None,
                        "grip": None,
                        "result": "pass",
                        "new_capture": True,
                        "operator_reviewed": True,
                    },
                )
                grades[key][1] = {"clip_sha256": second_clip, "crossing": True, "contained": True}
                entries[key]["events"].append(alt)
                entries[key]["calls"].append(
                    {"prompt_tokens": 500, "generated_tokens": 30, "design_sha256": plan["initial"]["design"]}
                )
        save(folder / "returns.json", entries)
        save(folder / "observer.json", grades)
        with (
            patch("forge.pilot.inspect_kit", return_value=plan["initial"]),
            patch("forge.pilot._check_trial"),
        ):
            result = audit(folder, sig)
            tab = result["summary"]["agreement"]
            self.assertEqual((tab["successes"], tab["chassis"], tab["attempts"]), (2, 2, 4))
            self.assertEqual(tab["false_pass_rate_scored"], 0.5)
            self.assertEqual(result["comparisons"]["agreement_minus_direct/wasted"]["estimate"], -1)
            changed = deepcopy(result["assignments"])
            changed[0]["deviations"] = ["cost"]
            self.assertIsNone(analyze(changed)["comparisons"])
            one, two = list(entries)[:2]
            bad = deepcopy(entries)
            bad[two]["events"][0]["chassis"] = one
            save(folder / "returns.json", bad)
            with self.assertRaisesRegex(ValueError, "chassis reused"):
                audit(folder, sig)
            save(folder / "returns.json", entries)
            grades[one][0]["crossing"] = True
            save(folder / "observer.json", grades)
            with self.assertRaisesRegex(ValueError, "observer label"):
                audit(folder, sig)
            grades[one][0]["crossing"] = False
            save(folder / "observer.json", grades)
            record = read(folder / (one + ".json"))
            record["clip_sha256"] = read(folder / (two + ".json"))["clip_sha256"]
            save(folder / (one + ".json"), record)
            grades[one][0]["clip_sha256"] = record["clip_sha256"]
            save(folder / "observer.json", grades)
            with self.assertRaisesRegex(ValueError, "reused trial"):
                audit(folder, sig)


def receipt(slot, event):
    return {
        "reason": "accounting fixture",
        "reviewed": True,
        "model_sha256": MODEL,
        "seed": slot["seed"],
        "cost": 1,
        "minutes": 4,
        "measurement": None,
        "calls": [],
        "events": [event],
    }


if __name__ == "__main__":
    unittest.main()
