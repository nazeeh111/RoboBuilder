"""Post-score films of a retained brake and an earlier brake. No acquisition code is changed."""

from __future__ import annotations

import base64
import hashlib
import tempfile
from pathlib import Path

from checks.motion.preload_test import FIRST, RETRY, inputs, plan, trial
from checks.motion.records import emit
from forge.io import read, require, sha
from forge.repair.chassis import HERE
from forge.repair.passage import read_rgb
from forge.repair.preload import Reader

FILMS = HERE / "preload-films.json"
KEYS = {"P88": "314/00/P88", "P96": "248/04/P96"}


def tasks():
    for f, k in KEYS.items():
        for arm in ("start", "direct", "guard"):
            yield f.lower() + "-" + arm, k, arm


def source(key, arm):
    if arm == "start":
        return read(FIRST)["runs"][key]
    return read(RETRY)["runs"][key][arm]


def render():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        output = {}
        for name, key, arm in tasks():
            stage = "first" if arm == "start" else "retry"
            item = plan()[key]
            path = folder / (name + "-SIM.mp4")
            initial = read(FIRST)["runs"][key]
            command = 3050 if arm == "start" else initial["actions"][arm]
            row, evidence = trial(folder / name, item, stage, command, path)
            if evidence:
                row["poses"] = hashlib.sha256(evidence).hexdigest()
            recorded = source(key, arm)
            original = {k: v for k, v in recorded.items() if k != "actions"}
            changed = [k for k in original if original[k] != row[k]]
            print("DIAGNOSTIC", name, changed, flush=True)
            from checks.motion.beam_test import packed

            output[name] = {
                "sha256": sha(path),
                "video": base64.b64encode(path.read_bytes()).decode(),
                "render_record": row,
                "witness": packed(evidence) if evidence else None,
            }
            print("RENDER", name, sha(path), flush=True)
        emit("preload-films", output)


def inspect(folder):
    results = {}
    for name, key, arm in tasks():
        stage = "first" if arm == "start" else "retry"
        row = source(key, arm)
        settings = inputs(plan()[key], stage, "first" if stage == "first" else "guard")
        p = folder / (name + "-SIM.mp4")
        camera = settings["camera"]
        r = Reader(camera, settings["times"], settings["mode"])
        for rgb in read_rgb(p, 0):
            if r.observe(rgb)[1]:
                break
        if row["sensor"] is not None:
            # Video coding may alter individual votes. Check timing and withheld actions separately.
            event = row["sensor"]["event"]
            require(
                r.result and all(r.result[q] == event[q] for q in ("frame", "ms", "advanced", "reason")),
                "coded film changed the decision " + name,
            )
        results[name] = {
            "case": key,
            "arm": arm,
            "sha256": sha(p),
            "a": camera["a"],
            "b": camera["b"],
            "frame": r.result["frame"],
            "ms": r.result["ms"],
            "program_ms": row["ms"],
        }
    return results


def check():
    require(inspect(HERE) == read(FILMS), "changed timing demonstration")


if __name__ == "__main__":
    render()
