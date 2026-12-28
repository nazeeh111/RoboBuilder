"""Exercise the upstream Cross tools with rendered video before and after a camera-guided edit."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.lab import check as check_lab
from forge.io import ROOT, STUDY, digest, read, require, save, sha
from forge.lab import MARK
from forge.lab import run as run_lab
from forge.package import named, verify
from forge.vision import decoder, frames, signals
from robobuilder import simulate
from robobuilder.harness.broker import Broker
from robobuilder.harness.task import Task

STRESS = {"RB_SUPPLY_SCALE": "1.11", "RB_SETTLE_DELTA": "0.10"}
CAMERAS = ("follow", "overview")


def cameras(folder, name, output):
    result = {}
    for view in CAMERAS:
        src = folder / "video" / (view + ".mp4")
        sheet = folder / f"contact_{view}.jpg"
        require(
            src.is_file() and sheet.is_file() and sheet.read_bytes().startswith(b"\xff\xd8"),
            "missing official video or contact sheet",
        )
        path = output / f"{name}-{view}-SIM.mp4"
        subprocess.run(
            [
                decoder()[0],
                "-v",
                "error",
                "-nostdin",
                "-n",
                "-i",
                str(src),
                "-map",
                "0:v:0",
                "-map_metadata",
                "-1",
                "-c:v",
                "copy",
                "-metadata",
                f"comment={MARK}",
                "-movflags",
                "+faststart",
                str(path),
            ],
            check=True,
            timeout=90,
        )
        require(MARK.encode() in path.read_bytes()[:65536], "unmarked synthetic clip")
        sample = frames(path)
        require((sample == frames(src)).all(), "remux changed frames")
        metrics = signals(sample)
        metrics.pop("motion_curve")
        require(metrics["active_fraction"] > 0, "no camera motion")
        result[view] = {
            "file": path.name,
            "sha256": sha(path),
            "contact_sheet_sha256": sha(sheet),
            "bytes": path.stat().st_size,
            "motion": metrics,
        }
    return result


def call(broker, verb, *arguments):
    # Verified upstream CLI plus literal verbs. No shell, model-generated code, login or agent process.
    command = [sys.executable, str(ROOT / "robobuilder/agent_cli.py"), verb, *arguments]
    text = subprocess.check_output(
        command, env={**os.environ, "BENCH_SOCK": broker.path}, text=True, timeout=3700
    )
    row, end = json.JSONDecoder().raw_decode(text)
    if "error" in row:
        print("Tool error", verb, str(row.get("log_tail", row["error"]))[-620:], flush=True)
        raise RuntimeError("Cross tool failed")
    if verb == "simulate":
        require(text[end:].count("[contact sheet image") == 2, "missing broker camera responses")
    return row


def qualify(root, key, kit):
    meta = verify(kit)
    directory = root / key
    logs = []
    task = Task("ramp", 1, str(directory), logs.append)
    task.start_phase("cross", 1, 1.0)
    design = Path(task.ws) / "drive.json"
    shutil.copyfile(kit / "design.json", design)
    with Broker(task, logs.append) as broker:
        require(call(broker, "task") == read(kit / "course.json"), "different nominal course")
        require(call(broker, "budget")["sims_left"] == 1, "invalid starting allowance")
        require(call(broker, "validate", "drive.json")["ok"], "rejected hardware")
        result = call(broker, "simulate", "drive.json")
        print("CHECK", key, result["passed"], result.get("time_s"), result.get("failure"), flush=True)
        require(result["passed"] and result["budget"]["sims_left"] == 0, "nominal simulation failed")
        accepted = call(broker, "submit", "drive.json")
        require(accepted.get("accepted"), f"upstream submission refused {accepted.get('reason')}")
        require(call(broker, "budget")["sims_used"] == 1, "nudge consumed an extra proposal")
    done = task.end_phase("accepted")
    rec = done["accepted"]
    h = sha(design)
    require(
        h == meta["design_sha256"] == sha(Path(task.ws) / rec["file"]) == rec["sha"], "accepted file changed"
    )
    require(
        done["submits"] == 1 and len(rec["nudges"]) == 2 and all(n["passed"] for n in rec["nudges"]),
        "incomplete three-run check",
    )
    snapshot = Path(task.sim_info[h]["snap"])
    require(sha(snapshot) == h, "original submission snapshot drift")
    folder = Path(next(x["dir"] for x in logs if x["event"] == "sim_done"))
    record = {
        "variant": meta["variant"],
        "design_sha256": h,
        "plain_time_s": rec["time_s"],
        "mass_g": rec["mass_g"],
        "nudges": rec["nudges"],
        "sims_charged": rec["sims_used"],
        "commands": [e["name"] for e in logs if e["event"] == "tool_call"],
        "views": cameras(folder, key + "-nominal", root / "generated"),
    }
    print("CROSS_RECORD", json.dumps([key, record], separators=(",", ":")), flush=True)
    return record


def probe(root, key, kit):
    folder = root / (key + "-challenge")
    r = simulate.run(str(kit / "design.json"), "ramp", 1, env=STRESS, video=True, out_dir=str(folder))
    require("error" not in r and r.get("diverged") is not True and r["valid"], "missing challenge outcome")
    row = {
        k: r.get(k)
        for k in (
            "crossed",
            "time_s",
            "failure",
            "max_progress",
            "reached_goal_s",
            "broken_joints",
            "motor_program_log",
            "params_file",
        )
    }
    row.update(
        design_sha256=sha(kit / "design.json"), views=cameras(folder, key + "-stress", root / "generated")
    )
    print("STRESS_RECORD", json.dumps([key, row], separators=(",", ":")), flush=True)
    return row


def run(root):
    require(not root.exists(), "select a new output directory")
    require(
        not any(x in os.environ for x in (*STRESS, "RB_START_DY", "CSIM_PARAMS")),
        "external parameter override",
    )
    out = root / "generated"
    out.mkdir(parents=True)
    named("ridge96-prior", root / "Ridge96", root / "input")
    nominal = {"first": qualify(root, "first", root / "Ridge96")}
    demo = root / "demo"
    result = run_lab(demo, scene="overrun")
    check_lab(demo)
    stages = result["stages"]
    require(
        len(stages) == 2 and stages[0]["design_sha256"] == nominal["first"]["design_sha256"],
        "incorrect initial pairing",
    )
    nominal["next"] = qualify(root, "next", demo / "next")
    require(stages[1]["design_sha256"] == nominal["next"]["design_sha256"], "different proposed program")
    stress = {k: probe(root, k, demo / k) for k in ("first", "next")}
    report = {
        "physical_trials": 0,
        "engine": version("mujoco"),
        "upstream": read(STUDY / "split.json")["upstream"],
        "params_sha256": sha(ROOT / "robobuilder/sim/params/learned.json"),
        "intervention": STRESS,
        "nominal": nominal,
        "stress": stress,
        "planar": {
            r["folder"]: {
                "design_sha256": r["design_sha256"],
                "result": r["projection"]["reason"],
                "clip_sha256": r["clip_sha256"],
            }
            for r in stages
        },
    }
    save(out / "results.json", report)
    print("HARNESS_RESULT", digest(report), [stress[k]["crossed"] for k in ("first", "next")], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "out/harness")
    run(p.parse_args().out)
