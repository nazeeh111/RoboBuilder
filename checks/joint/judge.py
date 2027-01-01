"""Reconstruct frozen decisions from a single reading and execute them in independent dynamics."""

from __future__ import annotations

import argparse
import json
from bisect import bisect_left, bisect_right
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from checks.joint.world import World, watch
from checks.motion.records import emit
from forge.io import ROOT, digest, read, require, save, sha
from forge.joint.design import Program, initial
from forge.joint.session import Rig, parse_trace

HERE = ROOT / "study/joint"


def route(path, trial, rig):
    angle = path["angle"]
    if angle is None:
        require(not path["ends"] and len(path["cases"]) == 1, "unknown fallback")
        return path["cases"][0], None
    end = rig.relative_motion[-1][1]
    force = trial["torque"] * max(0.0, (angle - trial["onset"]) / (end - trial["onset"])) + trial["error"]
    edges = path["ends"]
    i = bisect_left(edges, force) + bisect_right(edges, force)
    return path["cases"][i], force


def decisions(folder):
    receipt = read(folder / "witness.json")
    data = folder / "Plans.zip"
    hidden = folder / "sealed.json"
    require(
        sha(data) == receipt["programs"] and sha(hidden) == receipt["hidden"],
        "file changed after reservation",
    )
    cases = read(hidden)["cases"]
    with ZipFile(data) as z:
        require(
            sorted(z.namelist()) == sorted(k + ".json" for k in cases) and len(cases) == 36,
            "drawings incomplete",
        )
        for k in sorted(cases):
            d = json.loads(z.read(k + ".json"))
            case = cases[k]
            item = d["input"]
            plan = d["plan"]
            require(digest(item) == plan["input"] and digest(item).startswith(k), "wrong input")
            rig = Rig.parse(item["task"])
            parse_trace(rig, item["trace"])
            programs = {}
            for uid, record in plan["programs"].items():
                require(digest(record).startswith(uid), "program changed")
                p = Program.restore(record)
                p.verify(rig)
                programs[uid] = p
            for j, trial in enumerate(case["tests"]):
                rows = {}
                for name, path in plan["paths"].items():
                    decision, nm = route(path, trial, rig)
                    uid = decision["id"]
                    p = programs[uid] if uid is not None else None
                    rows[name] = {
                        "case": k,
                        "load": j,
                        "family": case["family"],
                        "method": name,
                        "choice": uid,
                        "attempt": p is not None,
                        "predicted": decision["predicted"],
                        "worst": decision["worst"],
                        "parts": len(p.eyes) if p else 0,
                        "price": rig.price(p.eyes) if p else 0.0,
                        "angle": path["angle"],
                        "reading": nm,
                        "probe": path["price"],
                        "miss": rig.contact.miss if rig.contact else 40.0,
                    }
                yield rig, programs, rows, World(**trial["world"])


def judge(folder, engine, steps=10):
    grades = {}
    same = {}
    count = 0
    for rig, programs, rows, truth in decisions(folder):
        k = rows["bare"]["case"]
        j = rows["bare"]["load"]
        scores = {}
        unique = {r["choice"] for r in rows.values() if r["attempt"]}
        for key in sorted(unique):
            p = programs[key]
            score, y = watch(rig, p, truth, engine, steps)
            if key == rows["bare"]["choice"]:
                require(
                    digest(p.record()) == digest(initial(rig).record())
                    or np.allclose(p.command, initial(rig).command, atol=1.0e-9, rtol=0),
                    "baseline mismatch",
                )
                base = same.setdefault(k, y[:, 0].copy())
                score["prefix_delta"] = round(float(np.max(abs(y[:, 0] - base))), 8)
            scores[key] = score
            count += 1
        grades[f"{k}/{j}"] = scores
    require(len(grades) == 108, "missing assignments")
    print("Verified", engine, steps, len(grades), "tasks", count, "executions")
    return {"engine": engine, "steps": steps, "grades": grades, "receipt": sha(folder / "witness.json")}


def expand(folder, report):
    require(
        report["receipt"] == sha(folder / "witness.json") and report["engine"] in ("box", "mj"), "wrong judge"
    )
    rows = []
    for _, _, task, _ in decisions(folder):
        first = task["bare"]
        choices = report["grades"][f"{first['case']}/{first['load']}"]
        base = choices[first["choice"]]
        require(
            set(choices) == {r["choice"] for r in task.values() if r["attempt"]},
            "missing or extra program grade",
        )
        for row in task.values():
            grade = choices.get(row["choice"])
            rows.append(
                dict(
                    row,
                    engine=report["engine"],
                    baseline=base["passed"],
                    prefix_delta=base["prefix_delta"],
                    passed=grade["passed"] if grade else False,
                    failures=grade["failures"] if grade else ["stop"],
                )
            )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine", choices=["box", "mj"])
    p.add_argument("--folder", type=Path, default=HERE)
    p.add_argument("--steps", type=int, choices=[10, 20], default=10)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--emit", action="store_true")
    a = p.parse_args()
    require(not a.out.exists(), "new destination required")
    result = judge(a.folder, a.engine, a.steps)
    save(a.out, result)
    if a.emit:
        emit(a.engine + str(a.steps), result)
