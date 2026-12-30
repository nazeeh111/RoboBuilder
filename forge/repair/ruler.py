"""Identify a tested drawing, compare stop windows and save a simulation-only timing comparison."""

from __future__ import annotations

import argparse
import json
import math
import tempfile
from pathlib import Path

from checks.motion.slope_gate import (
    CHALLENGES,
    FRAMES,
    GATE,
    INITIAL,
    SLOPES,
    STOCK,
    TIMES,
    draft,
    slots,
)
from forge.assembly import sequence
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, read, require, sha
from forge.package import inventory, table
from forge.repair.delta import hardware
from forge.repair.event import guide
from forge.repair.kit import task
from forge.repair.landmark import Landmark
from forge.repair.restart import NOTICE

FORMAT = "robobuilder-drawing-1"
RECORD = "ab05344c678749207e69ed6ceba09340e9820ab353e965bbff583467af96d1cb"
REASONS = {
    "outside": "No tested drawing fits. Check the foot, horizontal distance and vertical rise. A new drawing needs its own simulation.",
    "ambiguous": "Several drawings fit. Measure from the floor to the top of the landing. Reduce the uncertainty if their height ranges overlap.",
    "rise": "Check the rise from the floor to the top of the landing before comparing programs.",
    "signal": "Locate the first frame where the hub midpoint reached the line. Without a clear crossing, stop.",
    "late": "The one-frame response allowance leaves no tested three-hold slot. Stop. The last slot is not a fallback.",
    "uncertain": "The program changes within the stated frame uncertainty. Recheck GO, the ruler and the first crossing.",
    "unchanged": "The existing 3.05 s time is the first common slot. Keep all parts and compare the actual delay with the simulation.",
    "compare": "Keep all 31 pieces. Compare only the indicated brake change in simulation. The result depends on this drawing and trigger.",
}

GUIDE = """# Drawing and brake comparison

**Simulation only. Keep power disconnected. No stock approval or physical result.**

Read decision.json. Inputs are a manually checked hypothesis within seven
released drawings. Any other obstacle needs fresh simulation. The measured
crest is horizontal distance from the panel foot to the level deck. Rise
is vertical height above the floor. Both are in mm. The same absolute
error bound applies independently to each measurement. These drawings use
a 460 mm hinged panel, rubber mat and level 352 mm landing. A match among
them cannot establish that a real ramp is identical.

Match the complete layout against before.json and the installed pieces
against inventory.csv. Both drives start on 1A at level 6 with a 25 mm
gap. No print or parts change is involved. Check the gap, assembly,
gear mesh, free rotation and leads without power. Do not reuse a timer
from a different chassis, camera or restart.

The first sample at or beyond line_mm is counted from GO at 8 Hz.
Use the visible hub midpoint. Frame zero is GO. The next 125 ms is
reserved for computation. Check both sides of the reported frame.
When either the drawing or the timer is unresolved, no target is issued.
Do not treat a missing marker, a late reading or a stale clip as a trigger.

Only a different, unambiguous time produces comparison/design.json and
comparison/program.json. These are inputs for custom simulation only.
The proof records the nominal run, 1 mm sideways shift and 50 ms command
delay used for this drawing. The stop test examines 501 samples over
five seconds. The stock comparison uses the same independent recorder
at nominal 30 degrees. It is separate from the official judge.

Repeat the complete custom simulations with independent perturbations.
Check support of each whole tyre, battery state, camera occlusion, motor
delay and stopping margin under an authorized bench protocol before
considering hardware. The screen tests wheel centres. It cannot certify
a physical stop. A change to the recording requires a new review.
"""


def pretty(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n"


def equipment(name, pages, home):
    stock = task()
    b, path = draft(name, INITIAL, home)
    before = read(path)
    report = inspect(path, stock)
    require(report["ok"] and not report["warnings"] and sum(report["bom"].values()) == 31, "check parts")
    layout = sequence(before, b.family, report)
    access = screen(path, layout)
    require(len(access["placements"]) == 31, "incomplete insertions")
    table(home / "inventory.csv", inventory(report, stock))
    common = {
        "before.json": path.read_text(),
        "inventory.csv": (home / "inventory.csv").read_text(),
        "ASSEMBLY.md": guide(before, layout, access, report["schedule"], label=name),
        "assembly.json": pretty(layout),
        "paths.json": pretty(access),
    }
    options = {}
    for t in TIMES:
        _, p = draft(name, t, home / str(t))
        proof = pages[str(STOCK)]["frames"][name][str(t)]
        require(
            sha(p) == proof["sha256"] and hardware(read(p)) == hardware(before), "layout or program mismatch"
        )
        current = inspect(p, stock)
        require(
            current["ok"] and not current["warnings"] and current["bom"] == report["bom"],
            "unavailable program",
        )
        options[str(t)] = {
            "comparison/design.json": p.read_text(),
            "comparison/program.json": pretty(current["schedule"]),
        }
    return {"common": common, "options": options}


def catalogue(*, packets=()):
    """Only public qualification runs. Never read test starts, retry records or scores."""
    require(sha(GATE) == RECORD, "different drawing screen")
    gate = read(GATE)
    data = {"format": FORMAT, "record": RECORD, "times": list(TIMES), "courses": {}, "reasons": REASONS}
    for s in (*SLOPES, STOCK):
        key = str(s)
        page = gate[key]
        course = {**page["drawing"], "frames": {}}
        for frame, span in FRAMES.items():
            m = page["frames"][frame]
            require(
                all(
                    m[t]["sha256"] == gate[str(STOCK)]["frames"][frame][t]["sha256"]
                    and m[t]["runs"].keys() == CHALLENGES.keys()
                    for t in m
                ),
                "inconsistent reference",
            )
            course["frames"][frame] = {
                "span_mm": span,
                "line_mm": 5 * Landmark(span, course["crest_mm"]).threshold,
                "crossed": slots(m, "crossed"),
                "held": slots(m, "held"),
                "counts": {
                    t: [
                        sum(v["complete"] and v[term] for v in m[t]["runs"].values())
                        for term in ("crossed", "held")
                    ]
                    for t in m
                },
            }
            if frame in packets:
                course["frames"][frame]["records"] = {t: pretty(m[t]) for t in m}
        data["courses"][key] = course
    if packets:
        with tempfile.TemporaryDirectory() as tmp:
            data["equipment"] = {f: equipment(f, gate, Path(tmp) / f) for f in packets}
        data["common"] = {"README.md": GUIDE, **{n: (ROOT / n).read_text() for n in NOTICE}}
    return data


def advise(data, frame, crest_mm, rise_mm=None, error_mm=1, trigger=None, jitter=0):
    def reading(x, lo, hi):
        return type(x) in (float, int) and math.isfinite(x) and lo <= x <= hi

    require(
        frame in FRAMES
        and reading(crest_mm, 1, 1000)
        and (rise_mm is None or reading(rise_mm, 1, 500))
        and reading(error_mm, 0, 25),
        "check frame and ruler",
    )
    require(
        type(jitter) is int
        and 0 <= jitter <= 3
        and (trigger is None or (type(trigger) is int and 0 <= trigger <= 31)),
        "use a trigger frame from 0 to 31 and uncertainty of 0 to 3 frames",
    )
    pages = data["courses"]
    fits = [
        s
        for s, d in pages.items()
        if abs(crest_mm - d["crest_mm"]) <= error_mm + 1e-9
        and (rise_mm is None or abs(rise_mm - d["rise_mm"]) <= error_mm + 1e-9)
    ]
    source = {
        "frame": frame,
        "crest_mm": crest_mm,
        "rise_mm": rise_mm,
        "error_mm": error_mm,
        "trigger": trigger,
        "jitter": jitter,
    }
    result = {
        "format": FORMAT,
        "record": data["record"],
        "input": source,
        "fits": fits,
        "dry_only": True,
        "physical_success": None,
        "line_mm": None,
        "time_ms": None,
        "stock_crossed": None,
        "stock_held": None,
        "tested_ms": [],
    }

    def answer(reason):
        return {**result, "status": reason, "why": data["reasons"][reason]}

    if len(fits) != 1:
        return answer("ambiguous" if fits else "outside")
    page = pages[fits[0]]["frames"][frame]
    result["line_mm"] = page["line_mm"]
    if rise_mm is None:
        return answer("rise")
    if trigger is None:
        return answer("signal")
    tested = [
        next((t for t in page["held"] if t >= 125 * (k + 1)), None) if 0 <= k <= 31 else None
        for k in range(trigger - jitter, trigger + jitter + 1)
    ]
    result["tested_ms"] = tested
    if len(set(tested)) != 1:
        return answer("uncertain")
    ms = tested[0]
    if ms is None:
        return answer("late")
    stock = pages[str(STOCK)]["frames"][frame]
    result.update(time_ms=ms, stock_crossed=ms in stock["crossed"], stock_held=ms in stock["held"])
    return answer("unchanged" if ms == INITIAL else "compare")


def files(data, result):
    name = result["input"]["frame"]
    machine = data["equipment"][name]
    out = {**data["common"], **machine["common"], "decision.json": pretty(result)}
    if len(result["fits"]) == 1:
        page = data["courses"][result["fits"][0]]
        out["drawing.json"] = pretty({k: v for k, v in page.items() if k != "frames"})
        out["initial-screen.json"] = page["frames"][name]["records"][str(INITIAL)]
        if result["status"] == "compare":
            t = str(result["time_ms"])
            out.update(machine["options"][t])
            out["comparison/target-screen.json"] = page["frames"][name]["records"][t]
            out["comparison/stock-screen.json"] = data["courses"][str(STOCK)]["frames"][name]["records"][t]
    return out


def audit(folder):
    require(
        folder.is_dir() and not folder.is_symlink() and all(not x.is_symlink() for x in folder.rglob("*")),
        "check the extracted directory",
    )
    result = read(folder / "decision.json")
    values = result["input"]
    require(values["frame"] in FRAMES, "unsupported frame")
    data = catalogue(packets=[values["frame"]])
    decision = advise(data, **values)
    require(pretty(result) == pretty(decision), "wrong timing decision")
    expected = files(data, decision)
    require(
        {str(x.relative_to(folder)) for x in folder.rglob("*") if x.is_file()} == set(expected),
        "different files",
    )
    for name, text in expected.items():
        if name in ("decision.json", "drawing.json"):
            if name == "decision.json":
                require(pretty(read(folder / name)) == text, "wrong decision")
            else:
                actual = read(folder / name)
                expected_drawing = json.loads(text)
                require(
                    actual == expected_drawing
                    and all(type(actual[k]) in (float, int) for k in actual if k != "geometry"),
                    "wrong drawing",
                )
        else:
            require((folder / name).read_bytes() == text.encode(), "changed " + name)
    return decision


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frame", choices=FRAMES)
    p.add_argument("--crest-mm", type=float)
    p.add_argument("--rise-mm", type=float)
    p.add_argument("--error-mm", type=float, default=1.0)
    p.add_argument("--trigger", type=int, help="first 8 Hz frame at or beyond the line, 0 to 31")
    p.add_argument("--jitter", type=int, default=0, help="plus or minus this many whole frames")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--out", type=Path)
    group.add_argument("--check", type=Path)
    args = p.parse_args()
    if args.check:
        result = audit(args.check)
    else:
        require(args.frame and args.crest_mm is not None, "provide --frame and --crest-mm")
        data = catalogue(packets=[args.frame] if args.out else [])
        result = advise(
            data, args.frame, args.crest_mm, args.rise_mm, args.error_mm, args.trigger, args.jitter
        )
        if args.out:
            args.out.mkdir(parents=True, exist_ok=False)
            for n, text in files(data, result).items():
                path = args.out / n
                path.parent.mkdir(exist_ok=True)
                path.write_text(text)
            audit(args.out)
    print(pretty(result))


if __name__ == "__main__":
    main()
