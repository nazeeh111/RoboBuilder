"""Product-level contracts on the actual demonstration files. No hardware or network."""

from __future__ import annotations

import csv
import io
import tempfile
import unittest
from pathlib import Path

import numpy as np

from checks.joint.cell import DIR, task
from forge.io import ROOT, digest, read
from forge.joint.camera import Camera, Track, track
from forge.joint.challenge import check, compatible
from forge.joint.design import Program, evaluate, initial
from forge.joint.evidence import explain
from forge.joint.hardware import inspect
from forge.joint.limits import holding_floor
from forge.joint.package import binary, render, verify, write
from forge.joint.player import commands
from forge.joint.response import control
from forge.joint.session import analyze, parse_trace, trace_csv
from forge.joint.task import RAD, Eye, Rig

HERE = ROOT / "study/joint"


class EngineeringReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rig, cls.z = task("press")
        cls.s = analyze(cls.rig, cls.z)
        cls.answer = {"angle_deg": 65.0, "Nm": 0.085714}
        cls.b = explain(cls.s.engine, cls.rig, [cls.z])
        cls.d = cls.s.choose(reading=cls.answer)
        cls.c = check(cls.s, cls.d, fits=cls.b)

    def test_one_sensor_two_decisions(self):
        self.assertEqual(self.s.choose().action, "measure")
        self.assertEqual(self.s.choose().inquiry["read_deg"], 65)
        original = self.d.program(self.s.proposal)
        new = self.c.decision.program(self.s.proposal)
        self.assertEqual([len(original.eyes), len(new.eyes)], [1, 2])
        self.assertGreater(self.c.report["initial_worst"]["ratio"], 1.8)
        self.assertLess(self.c.report["final_worst"]["ratio"], 0.5)
        self.assertEqual(self.c.report["fits"], int((self.b.models[:, 15:17] == 0).all(axis=1).sum()))
        self.assertEqual(self.c.models[:, 15:17].shape, (len(self.c.tests), 2))
        for test in self.c.tests:
            angle = test["contact_deg"]
            signal = test["Nm"] * max(0.0, 65 - angle) / (81 - angle)
            self.assertAlmostEqual(max(0.0, abs(signal - 0.085714) - 0.006), 0.0)
        _, _, _, r = evaluate(self.s.engine, self.rig, self.c.models, [original, new], refine=2)
        self.assertGreater(float(r[0].max()), 1.0)
        self.assertLess(float(r[1].max()), 1.0)

    def test_actual_challenge_report(self):
        committed = read(HERE / "twins.json")
        for solver in ("box", "mj"):
            results = read(HERE / f"twins-{solver}.json")
            self.assertEqual(results["programs"], digest(committed))
            a, b, c, d = results["results"]
            self.assertEqual(a["old"], b["old"])
            self.assertEqual(c["old"], d["old"])
            for rate in ("after", "fine"):
                self.assertEqual([t[rate]["passed"] for t in (a, b, c, d)], [True, False, True, True])
                self.assertIn("hold", b[rate]["failures"])

    def test_measurement_changes_feasible_set(self):
        with self.assertRaises(ValueError):
            self.s.choose(reading={"angle_deg": 64.99, "Nm": 0.09})
        stop = self.s.choose(reading={"angle_deg": 65, "Nm": 2.0})
        self.assertEqual(stop.action, "stop")
        self.assertFalse(stop.active)
        pairs = compatible(self.rig.contact, 81.0, self.answer)
        self.assertGreater(len(pairs), 12)
        self.assertTrue(any(abs(v - 0.32) < 1.0e-8 and a < 59 for a, v in pairs))
        from dataclasses import replace

        reverse = replace(self.rig.contact, onset=(-49.0, -59.0))
        self.assertEqual(
            [(-a, f) for a, f in pairs], compatible(reverse, -81.0, {"angle_deg": -65.0, "Nm": 0.085714})
        )

    def test_bridge_cannot_cover_an_axle_without_clearance(self):
        item = read(DIR / "lift.json")
        eye = Eye("E72", -14, 84, 88, True)
        inspect(Rig.parse(item), (eye,))
        for cap in (25, 30):
            item["fixture"]["bridge"]["axle_end_mm"] = cap
            with self.assertRaises(ValueError):
                inspect(Rig.parse(item), (eye,))
        with self.assertRaises(ValueError):
            inspect(self.rig, (eye._replace(raised=False),))
        with self.assertRaises(ValueError):
            inspect(self.rig, (eye, eye))

    def test_player_does_not_read_the_future(self):
        r = self.rig
        p = self.c.decision.program(self.s.proposal)
        q = self.c.curves[0][0]
        goal = r.profile()[0]
        for i in (0, 36, 104, len(q) - 1):
            b = q.copy()
            b[i:] += 0.2
            a = np.array(commands(p.record(), goal, b, *r.stroke, r.slew * RAD))
            np.testing.assert_allclose(a, control(r, p, b), atol=1.0e-12)
            np.testing.assert_allclose(a[: i + 1], self.c.curves[1][0, : i + 1, 4], atol=1.0e-12)
            self.assertLessEqual(np.max(abs(np.diff(a))), r.slew * RAD * 0.01 + 1.0e-9)
        from dataclasses import replace

        p = replace(p, integral=100)
        with self.assertRaises(ValueError):
            p.verify(r)

    def test_stop_or_measurement_never_contains_rejected_commands(self):
        request = {"threads": 1, "resolution_deg": 0.23, "kind": "provided CSV", "query": True, "gauge": None}
        for kind, trace in (
            ("stop", trace_csv(self.rig, self.z.command, np.zeros_like(self.z.command))),
            ("measure", (DIR / "stall.csv").read_text()),
        ):
            packet = render(
                {
                    "Request.json": binary(request),
                    "Task.json": (DIR / "press.json").read_bytes(),
                    "Observation.csv": trace.encode(),
                }
            )
            self.assertFalse({"Motor.json", "Player.py", "Templates.pdf", "Assembly.md"} & packet.keys())
            with tempfile.TemporaryDirectory() as t:
                folder = Path(t) / "case"
                write(packet, folder)
                self.assertEqual(read(folder / "Decision.json")["status"], kind)
                with self.assertRaises(ValueError):
                    write(packet, folder)
                (folder / "Observation.csv").write_bytes(b"")
                with self.assertRaisesRegex(ValueError, "modified"):
                    verify(folder)

    def test_csv_contract(self):
        t = (DIR / "stall.csv").read_text()
        r = self.rig
        for text in (
            t.replace("0.00,", "0.05,", 1),
            t[:-100],
            t + "0,0,0",
            t.replace("command_deg", "actual"),
        ):
            with self.assertRaises(ValueError):
                parse_trace(r, text)
        rows = list(csv.reader(io.StringIO(t)))
        rows[4][2] = ""
        o = io.StringIO()
        csv.writer(o).writerows(rows)
        self.assertTrue(np.isnan(parse_trace(r, o.getvalue()).position[3]))

    def test_video_refuses_blank_scene_and_long_occlusion(self):
        cam = Camera.parse(read(DIR / "camera.json"))
        with self.assertRaisesRegex(ValueError, "contrast"):
            track(np.full((8, 288, 384, 3), 110, np.uint8), cam, self.rig.limits)
        y = np.ones(94)
        y[15:30] = np.nan
        with self.assertRaises(ValueError):
            Track(y, np.ones_like(y), 120.0).positions(self.rig.time)

    def test_no_bridge_if_rate_not_covered(self):
        from dataclasses import replace

        from forge.joint.rating import protect

        # Use the reviewed press program on the same unloaded hardware.
        # Without a workpiece there is no loaded resynthesis in this rule.
        bare = replace(self.s, rig=replace(self.rig, contact=None))
        held = protect(bare, self.c, 50.0)
        self.assertIsNone(held.decision.chosen)
        self.assertTrue(held.report["overload"])
        self.assertEqual(protect(self.s, self.c, 7.0).decision.chosen, self.c.decision.chosen)
        with self.assertRaises(ValueError):
            protect(self.s, self.c, -1.0)

    def test_no_motor_solution_for_example(self):
        self.assertGreater(holding_floor(self.rig, self.c.models)["least_shortfall_Nm"], 0.0)
        with self.assertRaises(ValueError):
            Program.restore(dict(initial(self.rig).record(), extra=42))


if __name__ == "__main__":
    unittest.main()
