"""Post-measurement synthesis. Match expensive trajectory budgets to an independent restart."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from checks.joint.unseen import draw, execute
from checks.joint.world import World, watch
from forge.io import digest, read, require, save, sha
from forge.joint.challenge import check
from forge.joint.design import Program, initial
from forge.joint.evidence import explain
from forge.joint.rating import protect
from forge.joint.rescue import revise
from forge.joint.session import Rig, analyze, audit, parse_trace

METHODS = ("original", "review", "repeat", "atlas")


def file(path, ratings=False):
    item = read(path)
    r = Rig.parse(item["task"])
    s = analyze(r, parse_trace(r, item["trace"]))
    fits = explain(s.engine, r, [s.z])

    def one(reply):
        if s.issue:
            return {"fee": 0, "outputs": dict.fromkeys(METHODS), "effort": {}}
        d = s.choose(reading=reply)
        original, _ = audit(s.engine, r, s.bank, s.proposal, d)
        start = check(s, d, fits=fits)
        outputs = {}
        work = {}

        def record(method, decision):
            p = decision.program(s.proposal)
            outputs[method] = p.record() if p else None

        record("original", original)
        record("review", start.decision)
        for method in ("repeat", "atlas"):
            result = revise(s, start, fits=fits, method=method)
            record(method, result.decision)
            work[method] = [
                result.report.get(k, 0) for k in ("combinations", "additional_runs", "verification")
            ]
        if ratings:
            original = outputs["atlas"]
            protected = protect(s, result, 7.0, fits=fits)
            record("atlas", protected.decision)
            outputs["nominal"] = original
            outputs["veto"] = None if "overload" in protected.report else original
            work["atlas"] = [
                protected.report.get(k, 0) for k in ("combinations", "additional_runs", "verification")
            ]
        return {"fee": (d.inquiry or {}).get("cost", 0.0), "outputs": outputs, "effort": work}

    # Don't load the fixed gauge experiment. Each reply is processed in isolation.
    answers = read(path.parent.parent / "replies.json")[path.stem]["choice"]
    result = [one(answers[0])]
    result.append(result[0] if answers[0] == answers[1] else one(answers[1]))
    print("filed", path.stem, flush=True)
    return {"input": item, "answers": answers, "results": result}


def submit(path):
    return path.stem, file(path)


def rated(path):
    return path.stem, file(path, True)


def grade(folder, engine, ratings=False):
    rows = {}
    truth = read(folder / "worlds.json")["cases"]
    with ZipFile(folder / "Branches.zip") as z:
        require(sha(folder / "worlds.json") == json.loads(z.read("receipt"))["truth"], "different case draw")
        for key, t in truth.items():
            d = json.loads(z.read(key + ".json"))
            require(digest(d["input"]).startswith(key), "different input")
            r = Rig.parse(d["input"]["task"])
            for i, (test, opt) in enumerate(zip(t["tests"], d["results"], strict=True)):
                w = World(**test["world"])
                old, _ = watch(r, initial(r), w, engine)
                scores = {}
                for name in ("original", "nominal", "veto", "atlas") if ratings else METHODS:
                    value = opt["outputs"].get(name)
                    p = Program.restore(value) if value else None
                    if p and digest(value) not in scores:
                        scores[digest(value)] = watch(r, p, w, engine)[0]
                    outcome = scores.get(digest(value))
                    rows[f"{key}/{i}/{name}"] = {
                        "passed": outcome["passed"] if outcome else False,
                        "parts": len(p.eyes) if p else 0,
                        "price": r.price(p.eyes) if p else 0,
                        "attempt": p is not None,
                        "probe": opt["fee"],
                        "baseline": old["passed"],
                        "prefix_contact": old["touched"],
                        "failures": outcome["failures"] if outcome else ["stop"],
                        "extra": opt["effort"].get(name, [0, 0, 0]),
                    }
    require(len(rows) == 192, "incomplete table")
    return {"engine": engine, "programs": sha(folder / "Branches.zip"), "rows": rows}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("draw", "file", "mj", "box"))
    p.add_argument("folder", type=Path)
    p.add_argument("--seed", type=int)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--out", type=Path)
    p.add_argument("--ratings", action="store_true")
    a = p.parse_args()
    if a.action == "draw":
        draw(a.folder, a.seed)
    elif a.action == "file":
        execute(a.folder, a.workers, rated if a.ratings else submit)
    else:
        value = grade(a.folder, a.action, a.ratings)
        if a.out:
            require(not a.out.exists(), "use a fresh file")
            save(a.out, value)
        else:
            from checks.motion.records import emit

            emit("refined", value)
