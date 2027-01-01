"""Post-score examples. The archived controller, motions and counterfactual grade must replay."""

from __future__ import annotations

import base64
import hashlib
import tempfile
from pathlib import Path

from checks.motion.approach_gate import GATE, menu, passes
from checks.motion.approach_test import FIRST, RETRY, inputs, plan, trial
from checks.motion.beam_record import deposit
from checks.motion.records import emit
from forge.io import digest, read, require, save, sha
from forge.repair.approach import request
from forge.repair.chassis import HERE
from forge.repair.passage import read_rgb
from forge.repair.preload import Reader

FILMS = HERE / "approach-films.json"
TASKS = {
    "fast-start": ("187/03/V96", "first"),
    "fast-stock": ("187/03/V96", "stock"),
    "fast-early": ("187/03/V96", "conditional"),
    "joint-stock": ("226/11/V88", "stock"),
    "joint-early": ("226/11/V88", "conditional"),
    "moved-early": ("226/11/V96", "conditional"),
    "steady-start": ("318/03/V96", "first"),
    "steady-stock": ("318/03/V96", "stock"),
}


def source(key, arm):
    return read(FIRST)["runs"][key] if arm == "first" else read(RETRY)["runs"][key][arm]


def render():
    gate = read(GATE)
    items = plan(gate)
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        output = {}
        for name, (key, arm) in TASKS.items():
            stage = "first" if arm == "first" else "retry"
            item = items[key]
            file = home / (name + "-SIM.mp4")
            action = 3050 if stage == "first" else arm
            row, raw = trial(home / name, item, stage, action, menu(gate, item["frame"]), file)
            if raw:
                row["poses"] = hashlib.sha256(raw).hexdigest()
            expected = {k: v for k, v in source(key, arm).items() if k != "actions"}
            print("DIAGNOSTIC", name, [k for k in row if row[k] != expected[k]], flush=True)
            output[name] = {
                "sha256": sha(file),
                "video": base64.b64encode(file.read_bytes()).decode(),
                "render_record": row,
            }
        emit("approach-films", output)


def inspect(folder):
    result = {}
    gate = read(GATE)
    cases = plan(gate)
    for name, (key, arm) in TASKS.items():
        stage = "first" if arm == "first" else "retry"
        item = cases[key]
        row = source(key, arm)
        times = menu(gate, item["frame"])
        args = inputs(item, stage, times)
        camera = args["camera"]
        p = folder / (name + "-SIM.mp4")
        reader = Reader(camera, times, args["mode"])
        for rgb in read_rgb(p, 0):
            if reader.observe(rgb)[1]:
                break
        e = reader.result
        decision = row["sensor"]["event"]
        require(
            e and all(e[k] == decision[k] for k in ("frame", "ms", "reason", "advanced")),
            "coded event differs " + name,
        )
        actual = 3050 if stage == "first" else request(e, times, early=arm == "conditional")
        require(actual == row["ms"], "different tested command")
        result[name] = {
            "a": camera["a"],
            "b": camera["b"],
            "case": key,
            "arm": arm,
            "frame": e["frame"],
            "sha256": sha(p),
            "record": digest(row),
            "program_ms": row["ms"],
            "stock_ms": e["ms"],
            "stock_pass": passes(gate[item["frame"]][str(row["ms"])]),
        }
    return result


def admit(path):
    data = read(path)
    require(data.keys() == TASKS.keys(), "missing or extra film")
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        for name, (key, arm) in TASKS.items():
            expected = {k: v for k, v in source(key, arm).items() if k != "actions"}
            r = data[name]
            require(r["render_record"] == expected, "changed rerun " + name)
            file = base / (name + "-SIM.mp4")
            file.write_bytes(base64.b64decode(r["video"], validate=True))
            require(sha(file) == r["sha256"], "different movie")
        save(base / FILMS.name, inspect(base))
        for p in base.iterdir():
            deposit(HERE / p.name, p.read_bytes())
    check()


def check():
    require(inspect(HERE) == read(FILMS), "changed demonstration")


if __name__ == "__main__":
    render()
