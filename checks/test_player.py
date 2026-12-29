"""Inject framing and scheduling faults while playing the real Ridge program in memory."""

from __future__ import annotations

import contextlib
import io
import json
import unittest
from zipfile import ZipFile

from checks.test_system import Wire
from forge.control import drive
from forge.io import ROOT, STUDY, read
from forge.preflight import cleared

PING = b"?\n"
GO = b"C 1 7 0\n"
BRAKE = b"C 1 brake 0\n"
FLOAT = b"C 1 0 0\n"


class MotorPlayer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(ROOT / "builds/Ridge96.zip") as z:
            cls.program = json.loads(z.read("program.json"))
        assert cls.program["ir"][-1]["t"] == 2.49

    def play(self, link):
        with contextlib.redirect_stdout(io.StringIO()):
            drive(link, self.program, lambda: link.t, link.sleep)

    def test_guide_describes_the_exact_fixed_program(self):
        raw = read(STUDY / "harness/preflight.json")
        bounds = [cleared(row) for row in raw["test_runs"]["d0"].values()]
        with ZipFile(ROOT / "builds/Ridge96.zip") as z:
            self.assertEqual(raw["programs"]["d0"], json.loads(z.read("manifest.json"))["design_sha256"])
            guide = z.read("TEST.md").decode()
        self.assertEqual(len(bounds), 16)
        self.assertEqual(sum(not r["success"] for r in bounds), 1)
        worst = min(r["margin_mm"] for r in bounds)
        self.assertIn(f"{worst:.2f} mm".replace("-", "−"), guide)

    def test_unidentified_bridge_receives_only_query(self):
        for bad in (b"", b"OK ir-bridge 1", b"OK ir-bridge 2\r\n", b"OK\n"):
            with self.subTest(reply=bad):
                link = Wire()
                link.readline = lambda bad=bad: bad
                with self.assertRaisesRegex(RuntimeError, "unexpected"):
                    self.play(link)
                self.assertEqual([p for _, p in link.sent], [PING])
                self.assertTrue(link.closed)

    def test_no_traffic_after_cancelled_countdown(self):
        link = Wire()
        old = link.sleep

        def cancel(dt):
            if link.sent:
                raise KeyboardInterrupt
            old(dt)

        link.sleep = cancel
        with self.assertRaises(KeyboardInterrupt):
            self.play(link)
        self.assertTrue(link.closed)
        self.assertEqual([p for _, p in link.sent], [PING])

    def test_no_append_to_partial_command(self):
        class ShortWrite(Wire):
            def write(self, frame):
                size = super().write(frame)
                return size - int(len(self.sent) == 3)

        link = ShortWrite()
        with self.assertRaisesRegex(RuntimeError, "incomplete serial write"):
            self.play(link)
        self.assertTrue(link.closed)
        self.assertEqual([p for _, p in link.sent], [PING, GO, GO])

    def test_unterminated_ack_cannot_continue(self):
        link = Wire()
        link.readline = lambda: b"OK ir-bridge 1\r\n" if len(link.sent) == 1 else b"OK"
        with self.assertRaisesRegex(RuntimeError, "unexpected"):
            self.play(link)
        self.assertTrue(link.closed)
        self.assertEqual([p for _, p in link.sent], [PING, GO, FLOAT])

    def test_unconfirmed_release_is_reported(self):
        link = Wire()
        read = link.readline
        link.readline = lambda: b"" if link.sent[-1][1] == FLOAT else read()
        with self.assertRaisesRegex(RuntimeError, "unexpected"):
            self.play(link)
        self.assertTrue(link.closed)
        self.assertEqual([p for _, p in link.sent[-2:]], [BRAKE, FLOAT])

    def test_pause_just_before_braking_does_not_repeat_full_power(self):
        class Paused(Wire):
            def sleep(self, dt):
                super().sleep(dt)
                if 7.0 < self.t < 7.01:
                    self.t = 7.485

        link = Paused()
        self.play(link)
        drive_times = [t - 5.0 for t, data in link.sent if data == GO]
        first_brake = next(t - 5.0 for t, data in link.sent if data == BRAKE)
        self.assertLessEqual(max(drive_times), 2.49 - 0.15)
        self.assertAlmostEqual(first_brake, 2.49, delta=0.006)
        self.assertEqual(link.sent[-1][1], FLOAT)

    def test_drop_late_refresh_instead_of_restarting(self):
        class Stalled(Wire):
            def sleep(self, dt):
                super().sleep(dt)
                if 5.10 < self.t < 5.11:
                    self.t = 6.55

        link = Stalled()
        with self.assertRaisesRegex(RuntimeError, "late refresh"):
            self.play(link)
        self.assertTrue(link.closed)
        self.assertEqual([p for _, p in link.sent], [PING, GO, FLOAT])


if __name__ == "__main__":
    unittest.main()
