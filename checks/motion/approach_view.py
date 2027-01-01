"""Review paired restarts after scoring, with no interface to a build or control process."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from checks.motion.approach_films import FILMS, TASKS
from checks.motion.approach_gate import GATE, passes
from checks.motion.approach_test import FIRST, RETRY
from checks.motion.tick import PATH as EXTRA
from forge.io import ROOT, digest, read, require, sha
from forge.repair.chassis import HERE
from forge.viewer_export import VIEWER, encoded

NAME = "Approach.html"


def result(row, eligible):
    w = row["window"] or {}
    return {
        "ms": row["ms"],
        "sent": row["change_s"],
        "receiver": max(row["brakes"].values(), default=None),
        "goal": row["goal_s"],
        "crossed": row["crossed"],
        "held": row["held"],
        "error": row["failure"],
        "lost": w.get("first_support_violation_s"),
        "eligible": eligible,
        "diverged": row["diverged"],
        "edge": w.get("worst_edge_mm"),
        "file": row["design_sha256"],
    }


def review():
    gate = read(GATE)
    starts = read(FIRST)["runs"]
    pairs = read(RETRY)["runs"]
    extras = read(EXTRA)
    cases = {}
    for k, g in sorted(pairs.items()):
        frame = k.split("/")[-1]
        values = cases[k] = {a: result(r, passes(gate[frame][str(r["ms"])])) for a, r in g.items()}
        timing = extras[frame]["data"]
        if k in timing["extra"]:
            values["tick"] = result(timing["extra"][k], passes(timing["screen"]))
        values["first"] = result(starts[k], True)
        values["event"] = g["stock"]["sensor"]["event"]
        values["start_event"] = starts[k]["sensor"]["event"]
    films = {}
    for name, meta in read(FILMS).items():
        key, arm = TASKS[name]
        v = HERE / (name + "-SIM.mp4")
        r = starts[key] if arm == "first" else pairs[key][arm]
        require(
            sha(v) == meta["sha256"] and digest(r) == meta["record"] and r["ms"] == meta["program_ms"],
            "incorrect example",
        )
        films[name] = {"video": encoded(v.read_bytes()), "case": key, "arm": arm}
    require(len(cases) == 92 and len(films) == 8, "missing camera comparisons")
    return {"films": films, "cases": cases, "digest": sha(HERE / "approach.csv")}


def html():
    template = (ROOT / "checks/motion/approach.html").read_text()
    for tag, file in (("SANS", "PlexSans.ttf"), ("MONO", "PlexMono.ttf")):
        template = template.replace("@" + tag + "@", encoded((VIEWER / "fonts" / file).read_bytes()))
    data = json.dumps(review(), sort_keys=True, allow_nan=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    return template.replace("@OFL@", (VIEWER / "fonts/OFL.txt").read_text()).replace("@DATA@", data)


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--out", type=Path, default=ROOT / "out" / NAME)
    file = cmd.parse_args().out
    require(not file.exists() and not file.is_symlink(), "use a fresh path")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(html())
    print("APPROACH", sha(file))
