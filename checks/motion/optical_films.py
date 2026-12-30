"""Make compact, labelled replays of fixed, already scored RGB interventions."""

from __future__ import annotations

import argparse
import base64
from pathlib import Path

import numpy as np

from checks.containment import measure
from checks.motion.landmark_test import build, config
from checks.motion.online import record_movie
from checks.motion.records import emit
from checks.motion.window_gate import approved, draft
from checks.motion.window_test import FIRST, RETRY, TABLE, Stream, plan
from forge.io import ROOT, read, require, save, sha
from forge.repair.video import decode

JOBS = {
    "arrival": ("32/05/G104", "first"),
    "trigger": ("32/05/G104", "live"),
    "miss": ("32/06/G104", "first_film"),
    "recover": ("32/06/G104", "live"),
}


def one(tag, folder):
    key, method = JOBS[tag]
    stage = "first" if method == "first" else "retry"
    item = plan()[key]
    meta = config(item, stage)
    fixed = 3050 if stage == "first" else 2750 if method == "first_film" else None
    _, p = draft(item["frame"], fixed or 4050, folder / "initial")
    sim = build(p, item, stage)
    sink = Stream(sim, meta, None if fixed else approved(read(TABLE), item["frame"]))
    sink.keep = True
    sim.record = sink
    try:
        r = sim.run(t_max=10, stop_on_result=False, fps=200)
    finally:
        sink.close()
    # Only compare to the earlier result after the entire simulation has ended.
    old = read(FIRST)["runs"][key] if stage == "first" else read(RETRY)["runs"][key][method]
    require(len(sink.frames) == 80 and not r["diverged"], "incomplete demonstration")
    brakes = {e.split(":")[0]: float(t) for t, e in r["events"] if e in ("motor_f: brake", "motor_r: brake")}
    m = measure(
        np.asarray(sink.positions),
        np.array(sink.times),
        r.get("reached_goal_s"),
        sim.ob.params["plateau_x_m"],
        sim.ob.params["rise_m"],
        brakes,
    )
    require(
        m == old["window"]
        and old["brakes"] == brakes
        and old["x"] == sink.trace
        and old["ms"] == (fixed or sink.issued)
        and old["event"] == sink.decision,
        "different trajectory",
    )
    if item["mirrored"]:
        # The mirror was previously applied just before the RGB process.
        # Preserve the rendered SIM legend at the top left in the viewing copy.
        for i, frame in enumerate(sink.frames):
            out = frame[:, ::-1].copy()
            out[:19, -46:] = frame[:19, 46:92]
            out[:19, :46] = frame[:19, :46]
            sink.frames[i] = out
    path = folder / (tag + "-SIM.mp4")
    record_movie(path, sink.frames)
    prefix = decode(path, {k: v for k, v in meta.items() if k not in ("span_mm", "crest_mm")})
    delta = [a - b for a, b in zip(prefix.x, sink.trace, strict=False)]
    result = {
        "sha256": sha(path),
        "source": key,
        "method": method,
        "camera": meta,
        "x_5mm": prefix.x[: len(sink.trace)],
        "flags": prefix.flags,
        "max_bin_difference": max(map(abs, delta), default=None),
        "matched_simulation": True,
    }
    print("MEASURE clip", tag, result["max_bin_difference"], len(delta), len(sink.trace), flush=True)
    emit("movie-" + tag, {"mp4": base64.b64encode(path.read_bytes()).decode()})
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "out/optical-films")
    a = p.parse_args()
    results = {name: one(name, a.out / name) for name in JOBS}
    save(a.out / "optical-films.json", results)
    emit("optical-films", results)
