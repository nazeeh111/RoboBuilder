"""Integration checks use real designs, task geometry, the native solver and a fake serial device."""

from __future__ import annotations

import contextlib
import io
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from forge import active, control, loop
from forge.assembly import sequence
from forge.design import Build, FAMILIES, check_input, draft, inspect, schedule
from forge.io import ROOT, STUDY, read, save, sha
from forge.package import PLANS, archive, check_binding, exact_verdict, motor_test, named, named_spec, verify
from forge.physics import Conditions, ensemble, profile, record, simulate, terrain


class Wire:
    def __init__(self, error=False):
        self.t = 0.0
        self.sent = []
        self.closed = False
        self.error = error

    def write(self, data):
        self.sent.append((self.t, data))

    def readline(self):
        if self.sent[-1][1] == b"?\n":
            return b"OK ir-bridge 1\n"
        return b"ERR bad command\n" if self.error else b"OK\n"

    def reset_input_buffer(self):
        pass

    def close(self):
        self.closed = True

    def sleep(self, seconds):
        self.t += seconds


class System(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.root = Path(cls.scratch.name)
        cls.task = read(ROOT / "examples/task.json")
        cls.kit = cls.root / "kit"
        cls.meta = named("ridge96", cls.kit, cls.root / "staging")
        cls.model = profile(cls.kit / "design.json")

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_release(self):
        manifest = verify(self.kit)
        self.assertTrue(manifest["official_pass"])
        self.assertIsNone(manifest["physical_pass"])
        v = read(self.kit / "checks.json")
        self.assertTrue(v["step_size"]["stable"])
        self.assertEqual(sum(v["mechanical"]["bom"].values()), 29)
        self.assertEqual(len(read(self.kit / "assembly.json")), 9)
        self.assertEqual(v["mechanical"]["warnings"], [])
        self.assertIn("C 1 brake 0", motor_test(self.kit))
        self.assertEqual(sha(self.kit / "design.json"), self.meta["design_sha256"])
        self.assertNotIn("@BUILD@", (self.kit / "viewer.html").read_text())
        for n in (1, 2):
            archive(self.kit, self.root / f"kit{n}.zip")
        self.assertEqual(sha(self.root / "kit1.zip"), sha(self.root / "kit2.zip"))
        destination = self.root / "unpacked"
        shutil.unpack_archive(self.root / "kit1.zip", destination)
        self.assertEqual(verify(destination), manifest)
        save(destination / "program.json", {})
        with self.assertRaises(ValueError):
            control.load(destination)
        with self.assertRaises(ValueError):
            verify(destination)

    def test_exact_commands(self):
        _, data = control.load(self.kit)
        self.assertEqual([control.command(e) for e in data["ir"]], ["C 1 7 0", "C 1 3 0", "C 1 brake 0"])
        for err in (False, True):
            serial = Wire(err)
            with contextlib.redirect_stdout(io.StringIO()):
                if err:
                    with self.assertRaises(RuntimeError):
                        control.drive(serial, data, lambda: serial.t, serial.sleep)
                else:
                    control.drive(serial, data, lambda: serial.t, serial.sleep)
            self.assertTrue(serial.closed)
            self.assertEqual(serial.sent[-1][1], b"C 1 0 0\n")
            if err:
                self.assertEqual(len(serial.sent), 3)
            else:
                first = {}
                for t, cmd in serial.sent[1:]:
                    first.setdefault(cmd, t - 5.0)
                self.assertAlmostEqual(first[b"C 1 3 0\n"], 2.24, delta=0.006)
                self.assertAlmostEqual(first[b"C 1 brake 0\n"], 3.03, delta=0.006)
                self.assertLess(max(b[0] - a[0] for a, b in zip(serial.sent[1:], serial.sent[2:])), 0.5)
        executable = self.root / "ir"
        subprocess.run(
            ["c++", "-std=c++17", "-Wall", "-Werror", str(ROOT / "checks/ir.cpp"), "-o", executable],
            check=True,
        )
        self.assertIn("1024", subprocess.check_output([executable], text=True))

    def test_inventory_and_collisions(self):
        p = self.kit / "design.json"
        requested = read(self.kit / "checks.json")["mechanical"]["bom"]
        self.assertTrue(inspect(p, {**self.task, "inventory": requested})["ok"])
        shortage = {**requested, "2780": 7}
        self.assertFalse(inspect(p, {**self.task, "inventory": shortage})["ok"])
        for bad in ({"2780": -1}, {"2780": True}, {"fake": 0}, {"99499c01": 3}):
            with self.assertRaises(ValueError):
                check_input({**self.task, "inventory": bad})
        invalid = draft(Build("pair", 80, "8:24"), None, None, self.root / "collide.json")
        report = inspect(invalid, self.task)
        self.assertFalse(report["ok"])
        self.assertTrue(any("overlap" in s for s in report["errors"]))
        chain = ROOT / "examples/chain.json"
        self.assertEqual(inspect(chain, self.task)["bom"]["3711"], 45)

    def test_assembly(self):
        for name in FAMILIES:
            path = ROOT / "examples" / (name + ".json")
            task = dict(self.task, max_parts=400, max_mass_g=2000)
            report = inspect(path, task)
            d = read(path)
            steps = sequence(d, name, report)
            self.assertEqual(len(d["connections"]), sum(len(s["joins"]) for s in steps))
            self.assertEqual(len(d["parts"]), sum(len(s["parts"]) for s in steps))

    def test_recorded_verdicts(self):
        for name, key in PLANS.items():
            with self.subTest(name=name), patch("forge.package.official") as live:
                task = read(
                    ROOT / "examples" / {"star8": "stairs.json", "rope": "rope.json"}.get(name, "task.json")
                )
                _, p = named_spec(key, self.root / key)
                verified = exact_verdict(p, task)
                live.assert_not_called()
                self.assertTrue(verified["passed"])
                self.assertEqual(verified["verification"]["origin"], "recorded")
                other = self.task if name in ("star8", "rope") else read(ROOT / "examples/stairs.json")
                with self.assertRaisesRegex(ValueError, "course"):
                    check_binding(verified, p, other["bench"], other["level"])
                live.side_effect = RuntimeError("uncached course")
                with self.assertRaisesRegex(RuntimeError, "uncached course"):
                    exact_verdict(p, other)
                live.assert_called_once_with(p, other["bench"], other["level"])
                new = read(p)
                new["motor_program"][-1]["t"] += 0.01
                save(p, new)
                with self.assertRaisesRegex(ValueError, "program"):
                    check_binding(verified, p, task["bench"], task["level"])

    def test_camera_measurement(self):
        bank = read(STUDY / "decision-bank.json")
        first = self.meta["variant"]
        results = []
        for tag in ("blocked", "tip", "short", "long"):
            for t in [6, 10, 14, 18, 22, 80]:
                cue = {"camera": tag, "approach_frame": t}
                outcome = loop.next_action(bank["controls"], bank["prior"], first, cue)
                results.append(outcome["action"])
                if outcome["action"] == "measure":
                    resumed = loop.next_action(bank["controls"], bank["prior"], first, cue, 0.85)
                    self.assertNotEqual(resumed["action"], "measure")
        self.assertIn("measure", results)
        self.assertIn("correct_and_reprogram", results)
        self.assertIn("stop", results)
        with self.assertRaises(ValueError):
            loop.next_action(bank["controls"], bank["prior"], "unknown", cue)
        with self.assertRaises(ValueError):
            loop.next_action(
                bank["controls"], bank["prior"], first, {"camera": "blocked", "approach_frame": -1}
            )

    def test_physics(self):
        m = self.model
        flat = terrain("flat", 1, m)
        challenge = terrain("ramp", 1, m)
        prog = schedule(2.0)
        result = simulate(
            [
                record(m, flat, prog, Conditions(power=0)),
                record(m, flat, prog, Conditions(grip=0)),
                record(m, flat, prog, trace=True),
                record(m, challenge, prog, Conditions(grip=0.13)),
                record(m, terrain("gap", 3, m), prog),
            ]
        )
        self.assertFalse(result[0]["passed"])
        self.assertFalse(result[1]["passed"])
        self.assertTrue(result[2]["passed"])
        self.assertGreater(len(result[2]["trace"]), 100)
        self.assertFalse(result[3]["passed"])
        self.assertFalse(result[4]["passed"])
        self.assertEqual(list(ensemble(100, 5)), list(ensemble(100, 5)))
        with self.assertRaises(ValueError):
            simulate(["RB1 invalid"])
        with self.assertRaises(ValueError):
            terrain("rope", 1, m)
        for b in ("steps", "bumps", "seesaw", "bridge", "wall", "gap_drop"):
            self.assertTrue(terrain(b, 2, m)[1])

    def test_ledger(self):
        study = read(STUDY / "active.json")
        self.assertEqual(len(study["episodes"]), 400)
        for ep in study["episodes"]:
            self.assertLessEqual(ep["cost"], 2.30 + 1e-8)
            self.assertLessEqual(len(ep["tries"]), 2)
            self.assertEqual(ep["chassis"], len({active.chassis(k) for k in ep["tries"]}))
            self.assertEqual(ep["wasted_chassis"], ep["chassis"] - ep["success"])
            self.assertAlmostEqual(
                ep["cost"], ep["experiments"] * 0.2 + ep["chassis"] * 0.8 + ep["requests"] * 0.1
            )
            self.assertLessEqual(ep["requests"], 1)
        self.assertTrue(study["summary"]["learned"]["changed_by_assay"] > 0)


if __name__ == "__main__":
    unittest.main()
