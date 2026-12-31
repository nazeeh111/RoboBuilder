"""Verify the bounded preload reader against simple, separately evaluated image windows."""

from __future__ import annotations

import unittest
from random import Random

import numpy as np

from checks.motion.preload_test import Isolated, inputs, plan
from forge.repair.beam import Beam, geometry
from forge.repair.passage import read_rgb
from forge.repair.passage_pack import demo_inputs
from forge.repair.preload import Reader, choices, replay, windows

MENU = (2750, 2850, 2900, 3000, 3050)


def example(label):
    path, c = demo_inputs(label)
    return {"a": c["a"], "b": c["b"], "span_mm": 112 if label == "miss" else 88}, read_rgb(path, 0)


def one_at_a_time(reader, series):
    """Check all intermediate states against the unmodified per-window Beam API."""
    clients = [Beam() for _ in reader.groups]
    seen = []
    for f, raw in enumerate(series):
        event = reader.push(raw)
        areas = [[raw[j] for j in ids] for ids in reader.areas]
        reason = None
        for c, group in zip(clients, reader.groups, strict=True):
            if c.result:
                continue
            vote = c.push([areas[j] for j in group])
            if vote:
                if vote["reason"] == "crossing":
                    seen.append(f)
                else:
                    reason = reason or vote["reason"]
        if reason is None and len(seen) == len(reader.groups):
            reason = "all observed"
        if reason is None and f >= reader.last:
            reason = "keep preloaded brake"
        if reader.seen != seen or (event and event["reason"]) != reason:
            raise AssertionError(("changed optical computation", f, event, reason))
        if reason:
            return event
    return None


class Guard(unittest.TestCase):
    def test_interval(self):
        rng = Random(8055)
        for item in plan().values():
            for stage in ("first", "retry"):
                cal = inputs(item, stage, "guard")["camera"]
                union = set(windows(cal, 2))
                for _ in range(20):
                    view = {**cal, **{k: [v + rng.uniform(-2, 2) for v in cal[k]] for k in ("a", "b")}}
                    if abs(view["a"][1] - view["b"][1]) > 3:
                        continue
                    w = geometry(view)
                    self.assertIn((*w["x"], w["y"][2], w["y"][3] - w["y"][2]), union)

    def test_validated_slots(self):
        cal, _ = example("launch")
        for slots in [[], [2750], [3050, 3000], [2650, 2650, 3050], [True, 3050], [1, 3050]]:
            with self.assertRaises(ValueError):
                Reader(cal, slots)
        for frame in range(26):
            ms = next((m for m in MENU if m >= (frame + 1) * 125), 3050)
            self.assertLessEqual(ms, 3050)
            for trigger in (False, True):
                d = choices(MENU, {"ms": ms, "crossed": trigger})
                self.assertEqual(d["direct"], 2750 if trigger else 3050)

    def test_isolated(self):
        for label, frame, ms in (("launch", 16, 2750), ("watch", 21, 2750), ("miss", 23, 3050)):
            cal, movie = example(label)
            reader = Isolated({"camera": cal, "times": MENU, "mode": "guard"})
            try:
                for im in movie:
                    if reader.observe(np.frombuffer(im, dtype=np.uint8).reshape(180, 320, 3)):
                        break
            finally:
                reader.close()
            parts = list(map(bytes.fromhex, reader.series))
            verdict = replay(cal, MENU, "guard", parts)
            self.assertEqual(verdict, reader.choice)
            self.assertEqual((verdict["frame"], verdict["ms"]), (frame, ms))
            self.assertEqual(verdict["advanced"], ms != 3050)
            if ms < 3050:
                self.assertGreaterEqual(ms - 125 * frame, 125)
            with self.assertRaises(ValueError):
                replay(cal, MENU, "guard", [*parts, parts[-1]])

    def test_pixel_oracle(self):
        # Include a decision, a late frame and a calibration near a change in row spacing.
        r = Random(771)
        for name in ("launch", "watch"):
            cal, images = example(name)
            reader = Reader(cal, MENU)
            s = [reader.observe(im)[0] for im in images if reader.result is None]
            self.assertEqual(one_at_a_time(Reader(cal, MENU), s), reader.result)
        cal = {"a": [72.5, 95], "b": [123.0, 95], "span_mm": 96}
        for noise in (0, 91, 255):
            reader = Reader(cal, MENU)
            series = [bytes([153]) * len(reader.locations)]
            series.extend(
                bytes(r.randrange(153 - noise // 2, 154 + min(noise // 2, 101)) for _ in reader.locations)
                for _ in range(23)
            )
            one_at_a_time(reader, series)

    def test_camera_loss_and_partial_trigger(self):
        cal, _ = example("watch")
        r = Reader(cal, MENU)
        still = bytes([208]) * len(r.locations)
        self.assertEqual(replay(cal, MENU, "guard", [])["ms"], 3050)
        dark = bytes(len(still))
        for bad in ([dark], [still, dark], [still] * 24):
            answer = replay(cal, MENU, "guard", bad)
            self.assertFalse(answer["advanced"])
            self.assertEqual(answer["ms"], 3050)
        # The central strip fires. A neighbouring view never receives the signal.
        _, trigger, _ = r.groups[0]
        x = bytearray(still)
        for i in {g[0] for g in r.groups}:
            for j in r.areas[i]:
                x[j] = 0
        for j in r.areas[trigger][1::3]:
            x[j] = 0
        event = replay(cal, MENU, "guard", [still] * 3 + [bytes(x)] * 21)
        self.assertGreater(event["events"], 0)
        self.assertLess(event["events"], event["windows"])
        self.assertFalse(event["advanced"])


if __name__ == "__main__":
    unittest.main()
