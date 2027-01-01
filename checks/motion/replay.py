"""Replay anonymous decisions, then join outcomes. No paid inference, physics calls or network."""

from __future__ import annotations

import argparse
import ast
import contextlib
import subprocess
import tempfile
from itertools import pairwise
from pathlib import Path

from checks.motion import (
    clearance,
    decide,
    edits,
    field_gate,
    field_test,
    first,
    fit,
    full_hold,
    gentle,
    reference,
    report,
    resolved,
    short_gate,
    short_test,
    stop_report,
)
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.bank import development
from forge.repair.chassis import FRAMES, HERE
from forge.repair.engine import library
from forge.repair.handoff import simulated
from forge.repair.isolated import SOURCES, isolate, version
from forge.repair.latch import observe

# Order is explicit. Each decision revision includes all proposals, but no grades for the proposed actions.
LOCKS = (
    ("new", "d30f715", "0b24e2c", "e9d3947", "2f6d87e", "regular.json"),
    ("ridge", "0b24e2c", "0b24e2c", "0b24e2c", "bfc00c4", "grade-ridge.json"),
    ("parts", "38cfe83", "0b24e2c", "41d4604", "c5c8930", "parts-grade.json"),
    ("wheel", "d99e7bc", "0b5d46b", "d565d10", "bfc00c4", "wheel-grade.json"),
    ("compact", "953bd4b", "953bd4b", "45f168a", "0ce10ba", "compact-grade.json"),
    ("field", "c27e13f", "953bd4b", "3f8ffd4", "1467b8b", "field-grade.json"),
    ("brake", "1d069a1", "1d069a1", "e262b70", "78b4968", "brake-full.json"),
)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def history():
    require(git("rev-parse", "--is-shallow-repository").strip() == b"false", "history requires a full clone")
    records = {}
    for name, plan, model, picks, scored, grade in LOCKS:
        for a, b in ((plan, picks), (model, picks), (picks, scored), (scored, "HEAD")):
            git("merge-base", "--is-ancestor", a, b)
        f = "study/motion/" + name + "-picks.json"
        require(git("show", picks + ":" + f) == (ROOT / f).read_bytes(), "choices changed since deposit")
        outcomes = [grade] + ({"new": ["grade-new.json"], "brake": ["brake-reduced.json"]}.get(name, []))
        for result in outcomes:
            path = "study/motion/" + result
            require(not git("ls-tree", picks, "--", path), "grade available before choice")
            revision = "d8e822e" if result == "grade-new.json" else scored
            require(
                git("show", revision + ":" + path) == (ROOT / path).read_bytes(),
                "outcomes changed since recording",
            )
        required = (
            SOURCES
            if name in ("new", "ridge", "parts")
            else clearance.PUBLIC
            if name == "wheel"
            else short_test.SOURCES
            if name in ("compact", "field")
            else ("repair/latch.py",)
        )
        for rel in required:
            require(
                git("show", model + ":forge/" + rel) == (ROOT / "forge" / rel).read_bytes(),
                "controller was edited after deposit",
            )
        records[name] = [git("rev-parse", k).decode().strip() for k in (plan, model, picks, scored)]
    # The online decisions happen while simulation is stepping. Only setup
    # and the reader can precede the outcomes, never a list of future events.
    plan, scored, adapter = "2f3f97e", "49710fe", "90b0e1c"
    for a, b in ((plan, scored), (scored, adapter), (adapter, "HEAD")):
        git("merge-base", "--is-ancestor", a, b)
    for name in ("checks/motion/rgb_worker.py", "forge/repair/latch.py", "checks/motion/online.py"):
        original = git("show", plan + ":" + name)
        require(original == git("show", scored + ":" + name), "RGB job changed before grading")
        current = (ROOT / name).read_bytes()
        if name.endswith("/online.py"):
            # The later experiment added a reader factory to two constructors.
            # Pin both harnesses and compare every operation outside that wiring.
            require(current == git("show", adapter + ":" + name), "different camera harness")

            def computation(raw):
                tree = ast.parse(raw)
                for section in tree.body:
                    if isinstance(section, ast.ClassDef) and section.name in ("Sink", "Reader"):
                        section.body = [
                            n
                            for n in section.body
                            if not (isinstance(n, ast.FunctionDef) and n.name == "__init__")
                        ]
                return ast.dump(tree)

            require(computation(original) == computation(current), "original optical experiment changed")
        else:
            require(original == current, "online controller changed")
    for name in ("online.json", "nominal-SIM.mp4", "timer-SIM.mp4"):
        require(
            git("show", scored + ":study/motion/" + name) == (HERE / name).read_bytes(),
            "online evidence changed",
        )
    require(not git("ls-tree", plan, "--", "study/motion/online.json"), "online grade present at reservation")
    records["online"] = [git("rev-parse", plan).decode().strip(), sha(HERE / "online.json")]
    for label, reserved, policy, initial, final in (
        ("landmark", "ab84182", "90b0e1c", "2b00635", "00bf5d6"),
        ("window", "c44e4d6", "f883687", "6ce13b0", "4224cbf"),
    ):
        chain = [reserved, policy, initial, final, "HEAD"]
        for a, b in pairwise(chain):
            git("merge-base", "--is-ancestor", a, b)
        for filename, deposit, prior in (
            (label + "-gate.json", policy, reserved),
            (label + "-first.json", initial, policy),
            (label + "-retry.json", final, initial),
        ):
            loc = "study/motion/" + filename
            require(not git("ls-tree", prior, "--", loc), "early deposit of " + loc)
            require(git("show", deposit + ":" + loc) == (HERE / filename).read_bytes(), "changed " + loc)
        for rel, expected_sha in read(HERE / (label + "-first.json"))["lock"]["sources"].items():
            require(
                git("show", policy + ":" + rel) == (ROOT / rel).read_bytes()
                and sha(ROOT / rel) == expected_sha,
                "changed " + rel,
            )
        records[label] = [git("rev-parse", rev).decode().strip() for rev in chain[:-1]]
    for rev, loc in (
        ("197b19c", "study/motion/TRACK_PLAN.md"),
        ("ebfefb2", "study/motion/hub-annotations.json"),
        ("c6ec1db", "forge/viewer/repair/hubs.js"),
        ("f883687", "study/motion/window-fit.json"),
    ):
        require(git("show", rev + ":" + loc) == (ROOT / loc).read_bytes(), "changed " + loc)
    return records


def qualifications(folder):
    passes = {}
    with (folder / "references.log").open("w") as log, contextlib.redirect_stdout(log):
        for name, wheels in (("qualification", False), ("wheels", True)):
            reference.check(folder / name, False, wheels=wheels)
            passes[name] = read(HERE / (name + ".json"))["verdicts"]
        for module, name in ((gentle, "gentle"), (short_gate, "compact"), (field_gate, "camera")):
            passes[name] = module.run(folder / name)
        for name in ("ridge", *FRAMES):
            passes[name] = edits.verify(name, folder / name)
        full_hold.run(folder / "stop")
    return {
        k: {"checked": len(t), "passes": sum(1 for v in t.values() if v["passed"]), "digest": digest(t)}
        for k, t in passes.items()
    }


def rebuild_choices(folder):
    menu, bank = library("ridge")
    require(
        fit.fit(menu, development(menu)) == read(HERE / "fit.json"), "development-only cross-validation drift"
    )
    require(len(bank["ramp"]) == 60, "wrong prior")
    outputs = {}
    for group in ("ridge", "new"):
        result = decide.predict(group, folder)
        require(result == read(HERE / (group + "-picks.json")), "changed choices")
        outputs[group] = result
    design, banks = library("new")
    sensor = read(HERE / "parts-picks.json")
    clips = resolved.reconstruction(
        read(HERE / "first.json"), sensor, read(HERE / "contacts.json")["primary"]
    )
    first.check(read(HERE / "first.json"), design)
    first.check(clips, design)
    jobs = decide.tickets("new", clips)
    require(
        sensor["code"] == version()
        and sensor["inputs"] == digest(jobs)
        and all(sensor[k] == outputs["new"][k] for k in ("fit", "models", "pool")),
        "changed contact model inputs",
    )
    order = sorted(jobs, key=lambda n: digest(jobs[n]), reverse=True)
    answers = isolate(design, banks, read(HERE / "fit.json"), [jobs[n] for n in order])
    require(dict(zip(order, answers, strict=True)) == sensor["proposals"], "order affected repairs")
    outputs["parts"] = sensor
    require(not short_test.strict_starts(), "original compact cohort must remain ineligible")
    for label in ("wheel", "compact", "field"):
        menu, _ = library(label)
        clips = read(HERE / (label + "-camera.json"))
        if label == "wheel":
            result = clearance.propose(clips, menu)
        elif label == "compact":
            result = short_test.propose(menu, clips)
        else:
            result = field_test.propose(menu, clips)
        require(result == read(HERE / (label + "-picks.json")), "isolated action drift for " + label)
        save(folder / (label + "-picks.json"), result)
        outputs[label] = result
        print("REPLAYED", label, len(clips), digest(result), flush=True)
    return {k: {"cases": len(v["proposals"]), "sha256": digest(v)} for k, v in outputs.items()}


def check_camera():
    entries = read(HERE / "field-camera.json")
    choices = read(HERE / "field-picks.json")
    summary = {
        "detections": 0,
        "obstructions": 0,
        "left": 0,
        "switched": 0,
        "max_error_mm": 0,
        "false_motion": 0,
    }
    for key, r in entries.items():
        a = choices["proposals"][key]
        b = choices["estimated"][key]
        blocked = r["calibration"]["obstruct"]
        summary["obstructions"] += int(blocked)
        summary["detections"] += int(bool(r["decoded"]))
        summary["left"] += int(r["calibration"]["camera"]["direction"] == "left")
        summary["switched"] += int(a["clearance"] != b["clearance"])
        summary["false_motion"] += int(blocked and bool(r["decoded"]))
        if r["decoded"]:
            for x, p in zip(r["decoded"], r["poses"], strict=True):
                summary["max_error_mm"] = max(summary["max_error_mm"], abs(x - p[0]) * 5)
        else:
            require(not any(a.values()) and r["flags"], "issued a repair without a track")
    require(not summary["false_motion"], "occluded marker accepted")
    return summary


def clips_test(path, rebuild):
    cases = list(read(HERE / "desk.json"))
    if rebuild:
        for name in ("deck", "first", "wheel-camera", "compact-camera", "field-camera"):
            cases.extend(read(HERE / (name + ".json")))
    checked = {}
    # Decode new MP4 bytes rather than comparing x to simulated poses.
    for index, case in enumerate(dict.fromkeys(cases)):
        key, _, obs, _ = simulated(case, path / str(index), display=False)
        checked[case] = {"first": key, "motion": digest(obs.x), "flags": len(obs.flags)}
    return {"decoded": len(checked), "digest": digest(checked)}


def parity():
    script = """
    const makeBrake=require('./forge/viewer/repair/latch.js'),cases=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
    process.stdout.write(JSON.stringify(cases.map(xs=>{const feed=makeBrake();let v=null;for(const x of xs){v=feed(x);if(v)break;}return v;})));
    """
    import json

    from forge.io import encode

    d = read(HERE / "brake-picks.json")
    samples = [v["prefix"] for g in ("full", "reduced") for v in d[g].values()]
    response = subprocess.check_output(["node", "-e", script], input=encode(samples), cwd=ROOT)
    require(json.loads(response) == [observe(s) for s in samples], "different event timing in the browser")
    return len(samples)


def run(folder, *, history_check=True, all_films=False, node=False, fast=False):
    folder.mkdir(parents=True, exist_ok=True)
    summary = {}
    if history_check:
        summary["chronology"] = history()
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        if not fast:
            summary["choices"] = rebuild_choices(folder)
            summary["qualifications"] = qualifications(folder)
            summary["movies"] = clips_test(stage / "films", all_films)
        if node:
            from checks.motion.parity import compare

            summary["browser_decisions"] = sum(
                compare(g) for g in ("ridge", "new", "parts", "wheel", "compact", "field")
            )
            summary["browser_events"] = parity()
            from checks.motion.pixel_parity import compare as check_pixels

            summary["browser_wheel_events"] = check_pixels()
        summary["camera"] = check_camera()
        # Only now do the stored outcomes enter scoring.
        result = report.run(folder)
        brakes = stop_report.result(stage / "braking")
        from checks.motion.stream_check import audit

        stream = audit()
    save(folder / "braking.json", brakes)
    expected = read(HERE / "expected.json")
    save(folder / "streaming.json", stream)
    for name, r in (("scores", result), ("braking", brakes), ("streaming", stream)):
        require(digest(r) == expected[name], name + " ledger differs")
    require(sha(folder / "attempts.csv") == expected["attempts.csv"], "different per-case ledger")
    from checks.motion import landmark_report, window_report

    for module, kind in ((landmark_report, "landmark"), (window_report, "window")):
        data = module.run(folder)
        require(
            data == read(HERE / (kind + ".json"))
            and sha(folder / (kind + ".csv")) == sha(HERE / (kind + ".csv")),
            "different restart results",
        )
        summary[kind] = digest(data)
    from checks.motion.after import recreate

    summary["later"] = recreate(folder, history_check)
    summary["verified"] = expected
    save(folder / "verified.json", summary)
    print("REPLAYED", digest(summary), flush=True)
    return summary


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--out", type=Path, default=ROOT / "out/verified-motion")
    a.add_argument(
        "--no-history", action="store_true", help="omit chronological verification on a shallow checkout"
    )
    a.add_argument("--node", action="store_true", help="also compare the browser implementations")
    a.add_argument(
        "--all-films", action="store_true", help="rerender the full set of distinct first attempts"
    )
    a.add_argument(
        "--scores-only", action="store_true", help="omit refitting, program compilation and video decoding"
    )
    args = a.parse_args()
    require(not (args.scores_only and args.all_films), "choose either camera or scoring checks")
    run(
        args.out,
        history_check=not args.no_history,
        all_films=args.all_films,
        node=args.node,
        fast=args.scores_only,
    )
