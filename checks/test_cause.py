"""Evidence boundaries for the original-only nomination and the independent score."""

from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from checks.motion.cause_observe import MEASURE, verify
from checks.motion.cause_report import (
    COMBINATIONS,
    DATA,
    DETAIL,
    HERE,
    OTHER,
    PROBE,
    RECOVERED,
    RESULTS,
    compare_prefix,
    comparison,
    contents,
    grid_records,
    investigation,
)
from checks.motion.cause_select import first_data, receipt
from checks.motion.distribution import unpack
from forge.cause import motion, nominate
from forge.io import read


class FirstObservation(unittest.TestCase):
    def test_incomplete_film(self):
        clip = read(MEASURE)
        camera = verify(clip)
        self.assertEqual(camera["gaps"], list(range(66, 84)))
        self.assertIsNone(camera["peak_range"])
        self.assertIsNone(camera["small_motion"])
        # Even observed zero movement would not establish a cause.
        anchor = [[60, 105], [96, 105]]
        traces = {k: [anchor] * 84 for k in ("search", "original")}
        self.assertTrue(motion(traces)["small_motion"])
        traces["search"][-1] = [[65, 105], [101, 105]]
        self.assertIsNone(motion(traces)["small_motion"])
        traces["search"][-1] = [[480, 105], [516, 105]]
        with self.assertRaises(ValueError):
            motion(traces)

    def test_no_second_design_or_result_in_selection(self):
        data = read(DATA)
        for group in data.values():
            # The choice can be reproduced with every other body and program deleted.
            group["runs"] = {COMBINATIONS[0]: group["runs"][COMBINATIONS[0]]}
        expected = read(PROBE)
        self.assertEqual(receipt(data, read(HERE / "separate-inputs.json")), expected)
        self.assertFalse(expected["install"])
        self.assertEqual(expected["fits"], [])
        self.assertEqual(expected["probe"], "supply60")
        inputs = first_data(data)
        self.assertFalse(nominate({"failed": True, "small_motion": True}, inputs)["fits"])
        inputs["released"]["plain"]["redesign"] = True
        with self.assertRaises(ValueError):
            nominate(expected["observation"], inputs)


class Review(unittest.TestCase):
    def test_timeout_cannot_be_overwritten(self):
        source = read(DATA)["supply60"]["runs"][COMBINATIONS[-1]]["plain"]
        replay = copy.deepcopy(source)
        replay.update(crossed=True, diverged=False, failure=None)
        # Even a later perfect match cannot reverse an earlier observed prefix mismatch.
        self.assertFalse(compare_prefix(source, replay, "power60", "plain")["used"])
        replay["samples"][12][1] += 0.001
        audit = compare_prefix(source, replay, "power60", "late")
        self.assertEqual(audit["first_different_sample"], 12)
        self.assertFalse(audit["used"])
        replay["samples"][12][0] += 0.05
        with self.assertRaises(ValueError):
            compare_prefix(source, replay, "power60", "plain")

    def test_receipt_binding(self):
        extra = read(RECOVERED)
        extra["power80"]["rows"]["offset"]["design"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "different probe"):
            grid_records(extra)
        other = read(OTHER)
        row = next(iter(other["bridge"]["runs"].values()))
        row["released"]["parameters"]["invented"] = 1
        with self.assertRaisesRegex(ValueError, "different probe"):
            comparison(other, read(PROBE))

    def test_offline_download_matches_inputs(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "case"
            bundle = Path(d) / "case.zip"
            investigation(out, bundle=bundle)
            data = read(out / RESULTS.name)
            self.assertFalse(data["installed"])
            self.assertEqual(data["total_simulations"], 84)
            self.assertEqual(data["reruns"], 10)
            self.assertGreaterEqual(data["missing"], 1)
            self.assertEqual(data["completed_timeouts"] + data["missing"], 10)
            self.assertEqual(data["comparison"]["assigned"], 23)
            self.assertEqual(data["comparison"]["paired"], 22)
            self.assertEqual(data["comparison"]["excluded"], ["seesaw-l2-sonnet"])
            self.assertEqual(len(data["comparison"]["prevented_false_passes"]), 11)
            self.assertEqual(len(data["comparison"]["new_misses"]), 9)
            supplement = read(out / "sensitivity.json")
            self.assertEqual(supplement["runs"], 2)
            self.assertEqual(supplement["comparison"]["paired"], 23)
            self.assertEqual(supplement["comparison"]["models"]["released"]["correct"], 11)
            self.assertEqual(data["physical_trials_performed"], 0)
            for panel in data["motor_and_body"].values():
                self.assertEqual([panel[k]["physical_crossings"] for k in COMBINATIONS], [0, None, None, 3])
            swap = data["unbuilt_predictions_given_matches"][COMBINATIONS[1]]
            self.assertEqual((swap["cord60"], swap["both"]), (0, 3))
            archive = unpack(bundle)
            self.assertEqual(archive, contents(out))
            self.assertEqual(archive[DETAIL.name], DETAIL.read_bytes())
            self.assertEqual(archive, unpack(HERE / "Investigation.zip"))
            self.assertNotIn(b"@DATA@", archive["index.html"])
            self.assertFalse(any(k.endswith(".mp4") for k in archive))
            with self.assertRaisesRegex(ValueError, "new investigation"):
                investigation(out)


if __name__ == "__main__":
    unittest.main()
