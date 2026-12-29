"""Check the frozen coding language through the original video-producing Cross client.

Only the verifier sees the complete table. The same pinned agent, lab and
policy code replays each call against the broker decisions.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.rescue import Bench, cells, guarded
from forge.active import Experiment
from forge.coder import Generator, conditions, library, run_episode
from forge.evaluate import ARMS
from forge.io import ROOT, STUDY, digest, read, require, save, sha
from robobuilder import courses


def cross(folder, path):
    """One fresh slot per unique proposal. No shell, credentials or generated code execution."""
    from checks.harness import call
    from robobuilder.harness.broker import Broker
    from robobuilder.harness.task import Task

    trace = []
    job = Task("ramp", 1, str(folder), trace.append)
    job.start_phase("cross", 1, 1.0)
    file = Path(job.ws) / "drive.json"
    shutil.copyfile(path, file)
    h = sha(path)
    with Broker(job, trace.append) as broker:
        request = call(broker, "task")
        budget = call(broker, "budget")
        require(budget["sims_left"] == 1 and budget["printed_part"] == "not allowed", "changed limits")
        require(call(broker, "validate", file.name)["ok"], "compiler produced an invalid assembly")
        plain = call(broker, "simulate", file.name)
        submitted = call(broker, "submit", file.name)
        paid = call(broker, "budget")["sims_used"]
    accepted = bool(submitted.get("accepted"))
    rec = job.end_phase("accepted" if accepted else "budget")
    final = rec["accepted"] if accepted else rec["best_attempt"]
    require(rec["submits"] == 1 and final["sims_used"] == paid == 1, "slot accounting drift")
    require(
        sha(file) == sha(job.sim_info[h]["snap"]) == sha(Path(job.ws) / final["file"]) == h,
        "submitted, simulated and archived bytes differ",
    )
    if accepted:
        require(final["sha"] == h and final["time_s"] == plain["time_s"], "acceptance drift")
    views = Path(next(r["dir"] for r in trace if r["event"] == "sim_done"))
    require(all(not n.get("error") for n in job.nudge_runs.get(h, [])), "incomplete offset or timing check")
    return {
        "course": digest(request),
        "sha256": h,
        "passed": accepted,
        "plain": bool(plain["passed"]),
        "s": plain["time_s"],
        "failure": plain.get("failure"),
        "nudges": {t["nudge"]: [t["passed"], t["time_s"]] for t in job.nudge_runs.get(h, [])},
        "charged": paid,
        "sheets": {k: sha(views / f"contact_{k}.jpg") for k in ("overview", "follow")},
    }


def measure(folder, programs, cases):
    require(
        not any(
            k in os.environ
            for k in ("RB_SETTLE_S", "CSIM_PARAMS", "RB_START_DY", "RB_SETTLE_DELTA", "RB_SUPPLY_SCALE")
        ),
        "external simulator override",
    )
    records = {}
    for key in sorted(cases):
        try:
            records[key] = cross(folder / "broker" / key, programs / key / "design.json")
        except Exception as error:
            print(f"::error::Incomplete Cross audit at {key} ({type(error).__name__})", flush=True)
            raise
        save(folder / "decisions.json", records)
        row = records[key]
        print("CROSS", key, row["passed"], row["s"], row["failure"], flush=True)
    # Expose only the numerical decisions and image digests, without storing raw recordings.
    for first in range(0, len(records), 4):
        chunk = {k: records[k] for k in sorted(records)[first : first + 4]}
        payload = json.dumps(chunk, sort_keys=True, separators=(",", ":"), allow_nan=False)
        print("::notice title=Cross verification::RB_DECISIONS " + payload, flush=True)
    return records


def verified_cases(records, programs, prior):
    """The broker, including its implicit nudges, must reproduce the frozen inputs."""
    from forge.package import exact_verdict

    require(set(records) == set(prior) and len(records) == 16, "missing program")
    course = digest(courses.task("ramp", 1))
    result = {}
    for key, row in records.items():
        path = programs / key / "design.json"
        old = exact_verdict(path, {"bench": "ramp", "level": 1})
        require(
            row["course"] == course
            and row["sha256"] == sha(path)
            and row["charged"] == 1
            and row["plain"] == old["plain"]["passed"],
            f"broker identity or nominal drift for {key}",
        )
        require(
            set(row["sheets"]) == {"follow", "overview"}
            and all(len(h) == 64 and len(bytes.fromhex(h)) == 32 for h in row["sheets"].values()),
            "missing camera digest",
        )
        nudges = {t["nudge"]: [t["passed"], t["time_s"]] for t in old["nudges"]} if row["plain"] else {}
        require(row["nudges"] == nudges, f"broker nudge drift for {key}")
        result[key] = {k: row[k] for k in ("sha256", "passed", "s", "failure")}
        require(result[key] == prior[key], f"broker and headless results differ for {key}")
    return result


def replay(codes, cases, name, platform):
    """Reuse only identical hashed Qwen3 calls, with the full cost charged in every arm."""
    is_first = name == "coder"
    local = STUDY / (name if platform == "mac" else "linux")
    report = read(local / ("report.json" if platform == "mac" else f"{name}.json"))
    responses = Generator(read(local / "completions.json"))
    truth = read(STUDY / name / "oracle.json")
    priors = read(STUDY / "decision-bank.json")["prior"]
    _, sensors = conditions() if is_first else cells()
    fields = (
        "model_calls",
        "official_checks",
        "tries",
        "requests",
        "success",
        "actions",
        "cost",
        "wasted_chassis",
    )
    totals = {}
    seen = set()
    for row in report["episodes"]:
        arm = row["arm"]
        ident = f"{row['bench']}/{row['seed']}"
        require((arm, ident) not in seen, "duplicate task")
        seen.add((arm, ident))
        lab = (Experiment if is_first else Bench)(truth[ident], sensors[ident])
        runner = run_episode if arm in ARMS else guarded
        actual = runner(arm, row["seed"], codes, cases, responses, lab, priors)
        require(all(row[k] == actual[k] for k in fields), f"broker feedback changed {name}/{arm}/{ident}")
        checks = actual["official_checks"]
        attempts = [k for k in checks if cases[k]["passed"]]
        require(attempts == actual["tries"] and 0 < len(checks) <= 4 and len(attempts) <= 2, "slot drift")
        totals.setdefault(arm, Counter()).update(
            tasks=1,
            charged=len(checks),
            rejected=len(checks) - len(attempts),
            accepted=len(attempts),
            solved=int(actual["success"]),
            physical_trials=0,
            wasted_chassis=actual["wasted_chassis"],
        )
    require(seen == {(a, s) for a in report["summary"] for s in truth}, "incomplete paired replay")
    return totals


def recorded():
    data = read(STUDY / "coder/cross.json")
    require(
        digest(data) == "4630ed7707e82b9a1a3ea9cf911979becede65178c4417aec26ddba9d5a65255",
        "native submission receipts changed",
    )
    return data


def run(folder, simulate=False):
    require(not folder.exists(), "choose a new output path")
    programs = folder / "programs"
    codes, prior = library(programs)
    records = measure(folder, programs, prior) if simulate else recorded()
    cases = verified_cases(records, programs, prior)
    totals = {}
    for platform in ("mac", "linux"):
        for name in ("coder", "rescue"):
            if platform == "mac" and name == "rescue" and not (STUDY / "rescue/report.json").exists():
                continue
            totals[platform + "/" + name] = replay(codes, cases, name, platform)
    save(folder / "report.json", {"record_digest": digest(records), "paired": totals})
    print("CROSS_CHECK", digest(records), sum(t["tasks"] for x in totals.values() for t in x.values()))
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulate", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "out/cross")
    args = parser.parse_args()
    run(args.out, args.simulate)
