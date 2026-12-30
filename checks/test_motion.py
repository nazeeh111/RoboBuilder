"""Repair is a dry, causal handoff. The test judge cannot be consulted by a decision."""

from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from checks.motion.decide import tickets
from checks.motion.report import archive, rows
from forge.io import digest, read, save, sha
from forge.package import motor_test, verify
from forge.repair.board import parse
from forge.repair.chassis import HERE
from forge.repair.delta import apply
from forge.repair.engine import drawing, library, propose
from forge.repair.guard import stability
from forge.repair.handoff import audit, example, measured, reproduce, run
from forge.repair.isolated import isolate
from forge.repair.kit import construct, lookup
from forge.repair.latch import observe
from forge.repair.video import CALIBRATION, Observation, sample

BASE = "pair-96-8x24-d2"
PAIR = ("deck02/283", "deck07/283")
JUMP = "joint/00/283/K88"


def act(name, mode="auto", stock="upstream"):
    key, d, _, r, failed = example(name)
    if not failed:
        raise AssertionError("not a failed start")
    return propose(key, Observation(tuple(r["decoded"]), tuple(r["flags"])), d, mode, stock)


class MotionRules(unittest.TestCase):
    def test_same_signature_diverging_tail(self):
        a, b = (act(n, "motion") for n in PAIR)
        for d in (a, b):
            self.assertEqual(
                (d["first"], d["motion"]["cue"], d["motion"]["approach_frame"]), (BASE, "short", 15)
            )
            self.assertIsNone(d["ablation"]["coarse"])
            self.assertIsNone(d["ablation"]["before"])
            self.assertEqual(d["ablation"]["after"], d["chosen"])
        self.assertEqual(a["chosen"], "pair-112-8x24-d3")
        self.assertEqual(b["action"], "stop")
        self.assertEqual([a["motion"]["rollback_mm"], b["motion"]["rollback_mm"]], [0, 45])
        self.assertEqual([act(n)["chosen"] for n in PAIR], [BASE + "@3500", BASE + "@3850"])
        for n in PAIR:
            _, board, _, r, _ = example(n)
            shift = stability(act(n), Observation(tuple(r["decoded"])), board)
            self.assertEqual(shift["changed"], 1)

    def test_swap_tails_without_carrying_identity(self):
        a, b = [example(k)[3]["decoded"] for k in PAIR]
        key, board, *_ = example(PAIR[0])
        one = propose(key, Observation(tuple(a[:17] + b[17:])), board, "motion")
        two = propose(key, Observation(tuple(b[:17] + a[17:])), board, "motion")
        self.assertIsNone(one["ablation"]["after"])
        self.assertEqual(two["ablation"]["after"], "pair-112-8x24-d3")

    def test_denied_extra_channels_and_scrambled_truth(self):
        source = read(HERE / "deck.json")
        r = source[PAIR[0]]
        tampered = {
            **r,
            "first_result": "pass",
            "poses": [],
            "landing_mm": 251,
            "trial_id": "id",
            "video_sha256": "unobserved",
        }
        a = tickets("ridge", {"x": r})["x"]
        b = tickets("ridge", {"z": tampered})["z"]
        self.assertEqual(a, b)
        pool, models = library("ridge")
        fit = read(HERE / "fit.json")
        responses = isolate(pool, models, fit, [b, a])
        self.assertEqual(responses[0], responses[1])
        for key in ("name", "hidden_success", "power", "seed", "simulation", "poses", "first_result"):
            with self.assertRaises(ValueError):
                isolate(pool, models, fit, [{**a, key: 1}])

    def test_fit_must_not_read_holdout(self):
        start, d, _, r, _ = example(PAIR[0])
        obs = Observation(tuple(r["decoded"]))
        from forge.repair import engine

        expected = propose(start, obs, d, "motion")
        allowed = {"fit.json"}

        def restricted(p):
            if Path(p).name not in allowed:
                raise AssertionError(p)
            return read(p)

        with patch.object(engine, "read", restricted):
            self.assertEqual(propose(start, obs, d, "motion"), expected)

    def test_inventory_counts_installed_and_excludes_beams(self):
        part = library("ridge")[0][BASE]["bill"]
        action = act(PAIR[0], "motion", part)
        self.assertEqual(action["action"], "stop")
        self.assertEqual(action["excluded_for_stock"]["pair-112-8x24-d3"], {"3703": 2})
        self.assertEqual(act(PAIR[1], "auto", {})["action"], "stop")
        with self.assertRaises(ValueError):
            act(PAIR[0], "auto", {"32018": True})

    def test_marker_faults_and_clock(self):
        key, d, _, r, _ = example(PAIR[0])
        for obs in [
            Observation(()),
            Observation(tuple(r["decoded"][:18])),
            Observation((-20,) * 49),
            Observation(tuple(x + 17 for x in r["decoded"])),
            sample([[40, 91], None] * 10, CALIBRATION),
            sample([[40, 91], [90, 91]] * 10, CALIBRATION),
        ]:
            self.assertIsNone(propose(key, obs, d, "auto")["chosen"])
        with self.assertRaises(ValueError):
            sample([], dict(CALIBRATION, answer="pass"))
        with self.assertRaises(ValueError):
            Observation((True,) * 49)
        with self.assertRaises(ValueError):
            Observation((1,) * 50)
        self.assertEqual(act("cut/00/117/K88")["action"], "stop")

    def test_unknown_side_sections(self):
        d = {
            "surface": "custom",
            "points": [[0, 0], [75, 0], [190, 42], [360, 43]],
            "bumps": [],
            "landing_mm": 325,
        }
        v = parse(d)
        self.assertEqual((v.goal, v.edge), (370, 685))
        for change in (
            {"points": [[0, 0], [42, 30], [40, 29]]},
            {"landing_mm": -1},
            {"bumps": [[40, 100]]},
            {"hidden": 1},
        ):
            with self.assertRaises(ValueError):
                drawing("field", {**d, **change})
        k, _, _, r, _ = example(JUMP)
        ans = propose(k, Observation(tuple(r["decoded"])), v, "auto")
        self.assertTrue(ans["chosen"] is None or ans["chosen"].startswith("K88-large-"))

    def test_block_unapproved_and_reject_modified_brake(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, bad = construct("SF104-large-1", Path(tmp) / "bad")
            with self.assertRaises(ValueError):
                lookup("SF104-large-1", bad)
            _, a = construct(BASE + "@3500", Path(tmp) / "a")
            _, b = construct(BASE + "@3850", Path(tmp) / "b")
            self.assertTrue(lookup(BASE + "@3500", a)["passed"])
            with self.assertRaises(ValueError):
                lookup(BASE + "@3500", b)
            with self.assertRaises(ValueError):
                construct(BASE + "@3801", Path(tmp) / "bad")

    def test_latch_never_peeks(self):
        def stream():
            yield from range(-20, 95, 3)
            raise AssertionError("read the future")

        def short():
            yield from range(-20, 96, 5)
            raise AssertionError("read one frame past the visible event")

        self.assertEqual(observe(short())["reason"], "crossing")
        self.assertEqual(observe(stream())["reason"], "timeout")
        self.assertEqual(observe([-20, -18, None, 100])["reason"], "invalid marker")
        self.assertIsNone(observe([])["brake_ms"])
        prefix = read(HERE / "brake-picks.json")
        for group in ("full", "reduced"):
            for item in prefix[group].values():
                again = observe(iter(item["prefix"]))
                self.assertEqual(again["brake_ms"], item["brake_ms"])
                self.assertEqual(again["frame"] + 1, len(item["prefix"]))
                self.assertEqual(item["sha256"], digest(item["prefix"]))


class DryRepair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)

    def test_end_to_end_frame_probe(self):
        folder = self.root / "diagnosis"
        d = run(folder, case=PAIR[1])
        self.assertEqual(d["chosen"], BASE + "@3850")
        self.assertEqual(read(folder / "diagnostics.json")["reference"]["held"], 0)
        self.assertIn("Stop before a powered trial.", (folder / "after/TEST.md").read_text())
        self.assertIn("No device opened", motor_test(folder / "after"))
        before = folder / "before.json"
        target = folder / "after/design.json"
        self.assertEqual(reproduce(folder, before, self.root / "recovered.json"), sha(target))
        self.assertEqual(verify(folder / "after")["dry_only"], True)
        with self.assertRaises(ValueError):
            run(folder, case=PAIR[1])
        patchfile = read(folder / "patch.json")
        with self.assertRaises(ValueError):
            apply(target, patchfile)
        source = folder / "first-SIM.mp4"
        new = run(self.root / "local", video=source, setup=read(folder / "setup.json"))
        self.assertEqual(d["chosen"], new["chosen"])
        self.assertIsNone(new["physical_pass"])
        self.assertEqual(audit(self.root / "local", source), new)
        self.assertFalse(any(p.suffix == ".mp4" for p in (self.root / "local").rglob("*")))
        with self.assertRaises(ValueError):
            measured(source, {**read(folder / "setup.json"), "verdict": True})
        other = {**read(folder / "setup.json"), "failed": False}
        self.assertEqual(run(self.root / "reported", video=source, setup=other)["action"], "stop")
        wrong = copy.deepcopy(patchfile)
        wrong["operations"][-1]["value"] = []
        save(folder / "patch.json", wrong)
        checks = read(folder / "receipt.json")
        checks["files"]["patch.json"] = sha(folder / "patch.json")
        save(folder / "receipt.json", checks)
        with self.assertRaises(ValueError):
            audit(folder)

    def test_hold_has_no_executable_target(self):
        folder = self.root / "stop"
        result = run(folder, case=PAIR[1], mode="motion")
        self.assertIsNone(result["chosen"])
        for path in ("after", "patch.json", "program.json", "exchange.json", "control.py"):
            self.assertFalse((folder / path).exists())
        self.assertEqual(audit(folder)["action"], "stop")

    def test_rebuild_variants(self):
        for i, (name, mode, parts, keep, kind) in enumerate(
            [
                (PAIR[0], "motion", 29, 27, "rails"),
                ("seam/00/117/L80", "auto", 31, 27, "wheels"),
                (JUMP, "auto", 31, 27, "wheels"),
                ("ribs/01/117/M112", "auto", 29, 14, "frame"),
            ]
        ):
            f = self.root / str(i)
            run(f, case=name, mode=mode)
            d = read(f / "exchange.json")
            self.assertEqual((d["target_parts"], d["reused"], d["kind"]), (parts, keep, kind))
            self.assertEqual(sum(d["pick"].values()) + keep, parts)
            self.assertTrue(read(f / "after/manifest.json")["dry_only"])
            self.assertEqual(
                len(read(f / "after/checks.json")["mechanical"]["insertion"]["placements"]), parts
            )
            if kind == "wheels":
                self.assertEqual(len(d["access"]["install"]), 4)
                self.assertTrue(
                    all(v["against"] == 30 for v in d["access"]["remove"] + d["access"]["install"])
                )
                self.assertEqual(d["pick"], {"32020c01": 4})
            if kind == "rails":
                self.assertEqual(d["pick"], {"3703": 2})
                self.assertEqual(d["return"], {"32018": 2})
                self.assertIn("hole 1", (f / "CHANGE.md").read_text().lower())


class PopulationTests(unittest.TestCase):
    def test_paired_outcomes_are_not_controller_features(self):
        for kind in ("ridge", "new", "parts", "wheel", "compact", "field", "recalibrated"):
            records = list(rows(kind))
            all_rows = [
                r
                for r in records
                if r["method"] == ("motion" if kind in ("ridge", "new", "parts") else "clearance")
            ]
            self.assertEqual(len(all_rows), len(archive(kind)[1]))
            for r in all_rows:
                self.assertEqual(r["built"], 1 + r["rebuild"])
                self.assertEqual(r["wasted"], r["built"] - r["won"])
                self.assertFalse(r["first_pass"] and r["attempt"])
                self.assertEqual(r["fail"], r["attempt"] + r["stop"])
                self.assertEqual(r["won"], r["rescue"] + r["first_pass"])
                self.assertFalse(r["rescue"] and not r["attempt"])
                self.assertEqual(
                    r["reference_misses"],
                    r["qualified_trials"]
                    - r["won"]
                    + (
                        r["won"]
                        if r["first_pass"]
                        and "-small-" in r["start"]
                        and kind in ("compact", "field", "recalibrated")
                        else 0
                    ),
                )

    def test_covered_failures_remain_stops(self):
        p, c, *_ = archive("field")
        bad = [k for k, v in c.items() if v["calibration"]["obstruct"]]
        self.assertEqual(len(bad), 36)
        self.assertTrue(all(not c[k]["decoded"] and not any(p[k].values()) for k in bad))
        self.assertEqual(sum(v["calibration"]["camera"]["direction"] == "left" for v in c.values()) % 2, 0)
