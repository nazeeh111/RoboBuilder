"""Cross-check the portable timing decisions and the limits of the optical instrument."""

import copy
import csv
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from checks.motion import (
    hub_test,
    landmark_report,
    window_fit,
    window_report,
    window_test,
)
from checks.motion.window_gate import TABLE, approved, draft
from forge.io import ROOT, read, save, sha
from forge.repair import restart, timing
from forge.repair.chassis import HERE
from forge.repair.landmark import Landmark
from forge.repair.landmark import decide as trigger
from forge.repair.retry_player import decide
from forge.repair.video import decode
from forge.repair.window import EARLY, USUAL, live_time


class RetryChecks(unittest.TestCase):
    def test_cutoff_and_qualification(self):
        m = window_fit.fit()
        self.assertEqual(m, read(HERE / "window-fit.json"))
        self.assertEqual({v["cutoff"] for v in m["without_angle"].values()}, {32})
        self.assertEqual(m["selected"], {"cutoff": 32, "held": 54, "observed": 14})
        bank = read(TABLE)
        for frame in bank:
            slots = approved(bank, frame)
            self.assertEqual(slots, (2750, *USUAL))
            times = {live_time({"reason": "crossing", "frame": i}, slots) for i in range(32)}
            self.assertEqual(times, set(slots) - {2850, 4050})
            self.assertEqual(live_time({"reason": "timeout", "frame": 31}, slots), 4050)
            self.assertFalse(set(EARLY[:-1]) & times)
        self.assertEqual(Landmark(96, 406.151).threshold, 94)

    def test_full_replay(self):
        for module, name in ((landmark_report, "landmark"), (window_report, "window")):
            with tempfile.TemporaryDirectory() as tmp:
                report = module.run(Path(tmp))
                self.assertEqual(report, read(HERE / (name + ".json")))
                self.assertEqual(sha(Path(tmp) / (name + ".csv")), sha(HERE / (name + ".csv")))
        source = read(HERE / "window-first.json")
        second = read(HERE / "window-retry.json")
        # A late switch to a comparator that won would invalidate the evidence.
        key = "32/06/G104"
        second["runs"][key]["selective"] = "live"
        with self.assertRaisesRegex(ValueError, "selection after scoring"):
            window_report.audit(source, second)
        source["runs"][key]["x"].append(88)
        with self.assertRaisesRegex(ValueError, "future"):
            window_report.audit(source)

    def test_independent_counts(self):
        with (HERE / "window.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 144 * 5)
        for arm, totals in read(HERE / "window.json")["all"].items():
            group = [row for row in rows if row["arm"] == arm]
            self.assertEqual(len({r["case"] for r in group}), 144)
            success = sum(int(x["held"]) for x in group)
            reads = sum(int(x["measured"]) for x in group)
            n = sum(int(x["tries"]) for x in group)
            self.assertEqual(success, totals["held"])
            self.assertEqual(reads, totals["observed_retries"])
            self.assertEqual(n, totals["trials"])
            self.assertAlmostEqual(
                (144 * 0.8 + n * 0.2 + reads * 0.1) / success,
                totals["camera_inclusive_per_success"],
                places=5,
            )

    def test_only_requested_prefixes(self):
        def poison():
            raise AssertionError("future motion read")
            yield None

        def guarded(x):
            yield from x
            yield from poison()

        base = restart.profiles()["G104"]
        examples = restart.samples()
        first = examples["early"]
        d = decide(base, first["crest_mm"], guarded(first["x"]), poison())
        self.assertEqual((d["action"], d["brake_ms"]), ("patch", 2750))
        self.assertEqual(decide({**base, "cutoff": 0}, first["crest_mm"], first["x"])["action"], "measure")
        late = examples["measure"]
        a = decide(base, late["crest_mm"], guarded(late["x"]))
        self.assertEqual((a["action"], a["brake_ms"]), ("measure", None))
        for new in ([None], late["x"], late["retry"][:4]):
            b = decide(base, late["crest_mm"], late["x"], new)
            self.assertEqual((b["action"], b["brake_ms"]), ("stop", None))
        b = decide(base, late["crest_mm"], guarded(late["x"]), guarded(late["retry"]))
        self.assertEqual((b["action"], b["brake_ms"]), ("event", 2750))
        self.assertEqual(decide(base, first["crest_mm"], examples["lost"]["x"])["action"], "stop")

    def test_offline_js_parity(self):
        data = read(window_test.FIRST)["runs"]
        retries = read(window_test.RETRY)["runs"]
        scenarios = window_test.plan()
        cases = []
        expected = []
        profiles = restart.profiles()
        for key, row in data.items():
            setup = scenarios[key]
            observed = retries[key]["live"]["x"] if key in retries else None
            for cutoff in (0, profiles[setup["frame"]]["cutoff"]):
                model = {**profiles[setup["frame"]], "cutoff": cutoff}
                for again in (None, observed) if observed else (None,):
                    case = [model, setup["crest_mm"], row["x"], again]
                    cases.append(case)
                    answer = decide(*case)
                    expected.append([answer["action"], answer["brake_ms"], answer["line_mm"]])
        code = """
        const logic=require('./forge/viewer/repair/retry.js');
        const items=JSON.parse(require("node:fs").readFileSync(0,'utf8'));
        process.stdout.write(JSON.stringify(items.map(row=>{
           const x=logic.advise(...row);return [x.action,x.brake_ms,x.line_mm]
        })));
        """
        raw = subprocess.check_output(
            ["node", "-e", code], cwd=ROOT, input=json.dumps(cases).encode(), timeout=60
        )
        self.assertEqual(len(expected), 440)
        self.assertEqual(json.loads(raw), expected)

    def test_mp4_retiming(self):
        recordings = read(HERE / "optical-films.json")
        for key, record in recordings.items():
            path = HERE / (key + "-SIM.mp4")
            self.assertEqual(sha(path), record["sha256"])
            self.assertTrue(record["matched_simulation"])
            cal = record["camera"]
            track = decode(path, {k: v for k, v in cal.items() if k not in ("span_mm", "crest_mm")})
            self.assertFalse(track.flags)
            ref = record["x_5mm"]
            self.assertEqual(len(track.x[: len(ref)]), len(ref))
            self.assertLessEqual(max(abs(a - b) for a, b in zip(track.x[: len(ref)], ref, strict=True)), 1)
            self.assertEqual(
                trigger(cal["span_mm"], cal["crest_mm"], track.x),
                trigger(cal["span_mm"], cal["crest_mm"], ref),
            )
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            _, p = draft("G104", 3050, home / "src")
            bad = home / "fail"
            cfg = read(ROOT / "examples/retry.json")
            other = read(ROOT / "examples/retry-camera.json")
            first, second = (HERE / (n + "-SIM.mp4") for n in ("arrival", "trigger"))
            for k, value in (
                ("marker", "com"),
                ("failed", False),
                ("landing_mm", 300),
                ("outcome", True),
                ("watch", 1),
            ):
                with self.assertRaises(ValueError):
                    timing.settings({**cfg, k: value})
            with self.assertRaises(ValueError):
                timing.run(bad, p, cfg, first, first, cfg["camera"])
            self.assertFalse(bad.exists())
            out = home / "case"
            d = timing.run(out, p, cfg, first, second, other)
            self.assertEqual((d["action"], d["brake_ms"]), ("event", 2750))
            self.assertEqual(d, timing.audit(out, first, second))
            self.assertIsNone(d["physical_pass"])
            with self.assertRaises(ValueError):
                timing.audit(out, second, first)
            changed = copy.deepcopy(d)
            changed["brake_ms"] = 2850
            save(out / "decision.json", changed)
            m = read(out / "manifest.json")
            m["files"]["decision.json"] = sha(out / "decision.json")
            save(out / "manifest.json", m)
            with self.assertRaises(ValueError):
                timing.audit(out)

    def test_unmarked(self):
        body = read(HERE / "hub-sim.json")
        self.assertEqual(sha(HERE / "unmarked-SIM.mp4"), body["clip_sha256"])
        report = hub_test.score_sim(body)
        self.assertEqual(
            (report["complete"], report["measured_pairs"], report["available_pairs"]), (5, 494, 568)
        )
        self.assertEqual(report["errors_over_5px"], 1)
        manual = read(HERE / "hub-annotations.json")
        field = read(HERE / "hub-gallery.json")
        self.assertEqual(field["tracker"], sha(hub_test.JS))
        self.assertEqual(field["annotation_sha256"], sha(hub_test.ANNOTATIONS))
        checked, visible = [], 0
        for key, marks in manual["files"].items():
            r = field["held_out"][key]
            self.assertEqual(r["start"], marks[0])
            for frame, pair, check in zip(manual["frames"][1:], marks[1:], r["checks"], strict=True):
                seen = r["readings"][frame]["points"] if frame < len(r["readings"]) else None
                delta = hub_test.error(seen, pair) if pair and seen else None
                self.assertEqual(check["difference"], delta)
                if pair:
                    visible += 1
                if delta:
                    checked.append(delta)
        self.assertEqual(visible, 10)
        self.assertEqual(len(checked), 4)
        self.assertEqual(hub_test.metrics(checked), field["summary"])
        subprocess.run(["node", "checks/motion/track_controls.cjs"], cwd=ROOT, check=True, timeout=120)


if __name__ == "__main__":
    unittest.main()
