"""One new draw after review. File all choices before either judge sees them.

A common intermediate gauge is an adversarial test for a fixed reading.
The freely chosen gauge (including the possibility of none) is tested too.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

from checks.joint.world import World, watch
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.joint.challenge import check
from forge.joint.design import Program, initial
from forge.joint.evidence import explain
from forge.joint.session import Rig, analyze, audit, parse_trace
from forge.joint.task import RAD

HERE = ROOT / "study/joint"


def draw(folder, seed):
    from checks.joint.reserve import FAMILIES, make

    rng = np.random.default_rng(seed)
    cases = {}
    folder.mkdir(parents=True, exist_ok=False)
    for f in FAMILIES[:4]:
        for j in range(6):
            item, truth = make(seed, f, j)
            task = item["task"]
            side = int(np.sign(task["motion_s_deg"][-1][1]))
            target = abs(task["motion_s_deg"][-1][1])
            c = task["workpiece"]
            c["onset_deg"] = [side * 50, side * 59]
            c["max_Nm"] = round(c["max_Nm"] * 1.18, 6)
            rig = Rig.parse(task)
            worlds = []
            x = 50 + 0.5 * (target - 50)
            early, late = map(float, (rng.uniform(50, 52), rng.uniform(57, 59)))
            torque = c["max_Nm"] * rng.uniform(0.73, 1.0)
            gauge = float(torque * (x - late) / (target - late))
            gap = 2 * np.arcsin(0.017 / (2 * 0.79 * rig.link.bar))
            for at in (early, late):
                k = gauge / ((x - at) * RAD)
                w = replace(
                    World(**truth["tests"][1]["world"]),
                    finger_rad=float(side * (at * RAD + gap)),
                    gate_k=float(k),
                )
                worlds.append({"onset": at, "world": w.record()})
            key = digest(item)[:16]
            cases[key] = {"tests": worlds, "family": f, "gauge": gauge, "angle": float(side * x)}
            save(folder / "inputs" / (key + ".json"), item)
    save(folder / "worlds.json", {"seed": seed, "cases": cases})
    print("Witness", sha(folder / "worlds.json"))


def plan_one(path):
    # Planning has no test engine, labels or scores. The input to the builder is a single trace.
    item = read(path)
    r = Rig.parse(item["task"])
    s = analyze(r, parse_trace(r, item["trace"]))
    if s.issue:
        result = {"ask": None, "issue": s.issue}
    else:
        d = s.choose()
        result = {"ask": d.inquiry["read_deg"] if d.action == "measure" else None, "issue": None}
    return path.stem, result


def submit(path):
    item = read(path)
    replies = read(path.parent.parent / "replies.json")[path.stem]
    r = Rig.parse(item["task"])
    s = analyze(r, parse_trace(r, item["trace"]))
    fits = explain(s.engine, r, [s.z])
    plans = {}
    for rule in ("fixed", "choice"):
        options = []
        for reply in replies[rule]:
            if s.issue:
                options.append({"original": None, "review": None, "checks": 0, "fee": 0.0})
                continue
            if rule == "fixed":
                # The registered midpoint purchase is imposed, even if a cheaper
                # gauge could suffice. No second readings or new proposals.
                from forge.joint.choice import decide, gauges

                _, price, _, lo, hi = list(gauges(r, s.bank.models))[1]
                active = tuple(
                    np.flatnonzero((lo - 1.0e-10 <= reply["Nm"]) & (reply["Nm"] <= hi + 1.0e-10)).tolist()
                )
                if not active:
                    options.append({"original": None, "review": None, "checks": 0, "fee": price})
                    continue
                d = decide(r, s.proposal)(active)
                d.inquiry = {"cost": price, "answer": reply}
            else:
                d = s.choose(reading=reply)
            baseline, _ = audit(s.engine, r, s.bank, s.proposal, d)
            reviewed = check(s, d, fits=fits)

            def record(decision):
                p = decision.program(s.proposal)
                return p.record() if p is not None else None

            options.append(
                {
                    "original": record(baseline),
                    "review": record(reviewed.decision),
                    "fee": (d.inquiry or {}).get("cost", 0.0),
                    "checks": reviewed.report.get("simulations", 0),
                }
            )
        plans[rule] = options
    print("file", path.stem, flush=True)
    return path.stem, {"input": item, "replies": replies, "results": plans}


def execute(folder, threads, planner=submit):
    paths = sorted((folder / "inputs").glob("*.json"))
    require(len(paths) == 24, "missing drawings")
    with ProcessPoolExecutor(threads) as ex:
        asks = dict(ex.map(plan_one, paths))
    save(folder / "requests.json", asks)
    tests = read(folder / "worlds.json")["cases"]
    replies = {}
    for key, item in asks.items():
        t = tests[key]
        angles = item["ask"]
        values = []
        for test in t["tests"]:
            values.append(
                None
                if angles is None
                else {
                    "angle_deg": angles,
                    "Nm": round(test["world"]["gate_k"] * max(abs(angles) - test["onset"], 0.0) * RAD, 8),
                }
            )
        replies[key] = {"fixed": [{"angle_deg": t["angle"], "Nm": round(t["gauge"], 8)}], "choice": values}
    save(folder / "replies.json", replies)
    with ProcessPoolExecutor(threads) as ex:
        plans = dict(ex.map(planner, paths))
    with ZipFile(folder / "Branches.zip", "x") as z:
        for k, row in sorted(plans.items()):
            z.writestr(ZipInfo(k + ".json"), encode(row), compress_type=ZIP_DEFLATED, compresslevel=9)
        z.writestr(ZipInfo("receipt"), encode({"truth": sha(folder / "worlds.json"), "asks": asks}))
    print("Frozen", sha(folder / "Branches.zip"))


def grade(folder, engine):
    truth = read(folder / "worlds.json")["cases"]
    rows = {}
    with ZipFile(folder / "Branches.zip") as z:
        require(sha(folder / "worlds.json") == json.loads(z.read("receipt"))["truth"], "different cases")
        for key, case in truth.items():
            plan = json.loads(z.read(key + ".json"))
            require(digest(plan["input"]).startswith(key), "drawing mismatch")
            r = Rig.parse(plan["input"]["task"])
            before = None
            for index, test in enumerate(case["tests"]):
                w = World(**test["world"])
                base, y = watch(r, initial(r), w, engine)
                if before is None:
                    before = y[:, 0]
                scores = {}
                for rule in ("choice", "fixed"):
                    opt = plan["results"][rule][index if rule == "choice" else 0]
                    for version in ("original", "review"):
                        value = opt[version]
                        price = parts = 0
                        outcome = None
                        if value:
                            p = Program.restore(value)
                            price = r.price(p.eyes)
                            parts = len(p.eyes)
                            if digest(value) not in scores:
                                scores[digest(value)] = watch(r, p, w, engine)[0]
                            outcome = scores[digest(value)]
                        rows[f"{key}/{index}/{rule}/{version}"] = {
                            "passed": outcome["passed"] if outcome else False,
                            "attempt": value is not None,
                            "parts": parts,
                            "price": price,
                            "probe": opt["fee"],
                            "checks": opt["checks"],
                            "baseline": base["passed"],
                            "delta_rad": round(float(max(abs(before - y[:, 0]))), 8),
                            "touched": base["touched"],
                            "failures": outcome["failures"] if outcome else ["stop"],
                        }
    require(len(rows) == 192, "missing result")
    return {"engine": engine, "rows": rows, "programs": sha(folder / "Branches.zip")}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("draw", "file", "mj", "box"))
    p.add_argument("folder", type=Path)
    p.add_argument("--seed", type=int)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.action == "draw":
        draw(a.folder, a.seed)
    elif a.action == "file":
        execute(a.folder, a.workers)
    else:
        result = grade(a.folder, a.action)
        if a.out:
            require(not a.out.exists(), "use fresh file")
            save(a.out, result)
        else:
            from checks.motion.records import emit

            emit("recheck", result)
