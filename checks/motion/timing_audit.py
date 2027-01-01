"""Build a stand-alone, post-score comparison. No code in forge.repair imports this module."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from checks.motion import preload_report, preload_test, unused
from checks.motion.beam_record import unpack
from forge.io import ROOT, read, require, sha
from forge.repair.chassis import HERE
from forge.viewer_export import VIEWER, encoded

NAME = "TimingAudit.html"


def measurements(row, token, item, source):
    times, pos = unpack(source[token], token)
    xyz = 1000 * pos
    x = xyz[:, :, 0] - item["crest_mm"]
    margin = np.minimum(np.minimum(x, 352 - x), 152 - np.abs(xyz[:, :, 1])).min(axis=1)
    height = xyz[:, :, 2].min(axis=1) - item["height_mm"]
    w = row["window"]
    require(
        round(float(margin.min()), 5) == w["worst_edge_mm"]
        and round(float(height.min()), 5) == w["worst_height_mm"]
        and len(times) == 501,
        "support record changed",
    )
    return {
        "t": [round(float(t), 4) for t in times],
        "m": [round(float(v), 2) for v in margin],
        "z": [round(float(v), 2) for v in height],
    }


def panel():
    details = read(HERE / "unused-results.json")
    optical = read(preload_test.RETRY)["runs"]
    rest = read(unused.DATA)["runs"]
    items = preload_test.plan()
    choices = read(preload_test.FIRST)["runs"]
    strict = {}
    with (HERE / "unused.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            strict[row["case"], int(row["ms"])] = bool(int(row["extra_margin"]))
    positions = {}
    for path in [*preload_report.CENTRES.glob("retry-*.json"), *unused.FOLDER.glob("*.json")]:
        positions.update(read(path))
    output = {}
    for case, arms in optical.items():
        i = items[case]
        simulated = unused.unique(arms)
        table = {**simulated, **{int(t): q for t, q in rest[case].items()}}
        audit = details["cases"][case]
        require(sorted(table) == list(preload_test.menus()[i["frame"]]), "incomplete row")
        group = {}
        for t in sorted(table):
            v = table[t]
            w = v.get("window")
            token = v.get("poses")
            status = (
                "diverged" if v["diverged"] else "held" if v["held"] else "lost" if v["crossed"] else "short"
            )
            group[str(t)] = {
                "state": status,
                "held": v["held"],
                "crossed": v["crossed"],
                "cause": v["failure"],
                "strict": strict[case, t],
                "extra": t not in simulated,
                "at": min(v["brakes"].values(), default=None),
                "goal": v["goal_s"],
                "loss": w["first_support_violation_s"] if w else None,
                "last": w["final_edge_mm"] if w else None,
                "range": w["last_range_mm"] if w else None,
                "design": v["design_sha256"],
                "pose": token,
                "path": measurements(v, token, i, positions) if token else None,
            }
        require(
            [int(t) for t, r in group.items() if r["held"]] == audit["held_ms"]
            and [int(t) for t, r in group.items() if r["strict"]] == audit["margin_ms"],
            "different timing envelope",
        )
        output[case] = {
            "frame": i["frame"],
            "angle": i["angle"],
            "rise": i["height_mm"],
            "index": i["index"],
            "slots": group,
            "selected": arms["guard"]["ms"],
            "direct": arms["direct"]["ms"],
            "first": choices[case]["sensor"]["event"]["frame"],
            "seen": arms["guard"]["sensor"]["event"],
            "status": audit["status"],
            "held": audit["held_ms"],
            "margin": audit["margin_ms"],
        }
    require(len(output) == 38 and sum(len(x["slots"]) for x in output.values()) == 190, "missing restart")
    return {"cases": output, "additional": details["additional"], "rows_sha256": sha(HERE / "unused.csv")}


def html():
    text = (ROOT / "checks/motion/timing_audit.html").read_text()
    data = json.dumps(
        panel(), ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
    ).replace("<", "\\u003c")
    for label, font in [("SANS", "PlexSans.ttf"), ("MONO", "PlexMono.ttf")]:
        text = text.replace("@" + label + "@", encoded((VIEWER / "fonts" / font).read_bytes()))
    return text.replace("@FONT_LICENSE@", (VIEWER / "fonts/OFL.txt").read_text()).replace("@RESULTS@", data)


def build(path):
    doc = html()
    require(
        not path.is_symlink() and (not path.exists() or path.read_text() == doc), "choose a fresh audit path"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(doc)
    print("TIMING AUDIT", path.name, sha(path))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "out" / NAME)
    build(p.parse_args().out)
