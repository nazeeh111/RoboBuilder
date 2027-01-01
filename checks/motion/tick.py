"""Additional timing check after scoring. It cannot change the baseline or ship an early clock."""

from __future__ import annotations

import argparse
import hashlib
import tempfile
from pathlib import Path

import numpy as np

from checks.containment import accepted, measure, rig
from checks.motion.approach_gate import (
    BASE,
    CHALLENGES,
    FRAMES,
    GATE,
    machine,
    menu,
    passes,
    verify,
)
from checks.motion.approach_test import RETRY, Capture, inputs, plan, unpack
from checks.motion.beam_record import deposit, normalize
from checks.motion.beam_test import build, packed, witness
from checks.motion.commission_bank import DESIGN
from checks.motion.mount_test import make_item
from checks.motion.passage_gate import test_run
from checks.motion.preload_report import margin
from checks.motion.records import emit
from forge.design import inspect
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.judge import check_binding, official
from forge.repair.approach import EARLY, request
from forge.repair.chassis import HERE
from forge.repair.kit import task

EXTRA = 2700
FILES = (
    "study/motion/TICK_PLAN.md",
    "study/motion/approach-retry.json",
    "study/motion/approach-gate.json",
    "checks/motion/tick.py",
    "checks/motion/approach_test.py",
    "checks/motion/commission_bank.py",
    "forge/repair/approach.py",
)
PATH = HERE / "tick.json"
FOLDER = HERE / "tick-centres"


def candidate(frame, home):
    p = machine(frame, BASE, home)
    d = read(p)
    d["motor_program"][-1]["t"] = EXTRA / 1000
    save(p, d)
    review = inspect(p, task())
    require(review["ok"] and not review["warnings"] and sum(review["bom"].values()) == 31, "invalid program")
    return p


def stock(frame):
    result = {}
    for j, setting in enumerate(CHALLENGES.values()):
        for k, v in enumerate(DESIGN):
            values = [*setting, *v[3:]]
            front, rear = FRAMES[frame]
            data = make_item(300, "D112", 0, [q for x in values for q in (x, x)])
            data.update(frame=frame, span_mm=front - rear)
            result[f"{j}/{k}"] = {**data, "mirrored": False}
    return result


def branches(frame):
    # This filter uses only the observed event, never a grade.
    panel = plan(read(GATE))
    times = menu(read(GATE), frame)
    return {
        k: panel[k]
        for k, g in read(RETRY)["runs"].items()
        if panel[k]["frame"] == frame and request(g["stock"]["sensor"]["event"], times, early=True) in EARLY
    }


class Earlier(Capture):
    def append(self, pose):
        pending = self.worker.choice is None
        super().append(pose)
        if pending and self.worker.choice is not None:
            e = self.worker.choice
            require(
                request(e, self.params["times"], early=True) in EARLY
                and self.issued is not None
                and self.issued + 0.124 <= EXTRA / 1000
                and self.sim._fired == {0}
                and self.sim.design.motor_program[-1]["t"] == e["ms"] / 1000,
                "not the same fast observation",
            )
            self.sim.design.motor_program[-1]["t"] = EXTRA / 1000


def acquire(frame):
    gate = read(GATE)
    times = menu(gate, frame)
    ids = verify(gate)
    data = {"lock": {p: sha(ROOT / p) for p in FILES}, "stock": {}, "extra": {}}
    positions = {}
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        p = candidate(frame, home / "new")
        j = official(p, "ramp", 1)
        entry = data["screen"] = {
            "judge": j,
            "stops": {k: test_run(p, sha(p), "B88", v) for k, v in CHALLENGES.items()},
        }
        print("QUALIFICATION", frame, passes(entry), flush=True)
        ids[frame + "/2700"] = sha(p)
        base = machine(frame, BASE, home / "start")

        def trial(u, arm):
            native = arm != "extra"
            sim = rig(base, sha(base), u["retry"][:3]) if native else build(base, u, "retry")
            require(
                abs(sim.ob.params["plateau_x_m"] * 1000 - u["crest_mm"]) < 0.01
                and abs(sim.ob.params["rise_m"] * 1000 - u["height_mm"]) < 0.01,
                "different ramp",
            )
            view = Capture if native else Earlier
            recorder = view(sim, u, "retry", arm if native else "stock", times)
            sim.record = recorder
            try:
                v = sim.run(t_max=10.0, fps=200, stop_on_result=False)
            finally:
                recorder.close()
            report = recorder.receipt()
            ms = request(report["event"], times, early=arm == "conditional") if native else EXTRA
            file = candidate(frame, home / "post") if ms == EXTRA else machine(frame, ms, home / "post")
            require(
                sim.design.motor_program == read(file)["motor_program"] and sha(file) == ids[f"{frame}/{ms}"],
                "program drift",
            )
            ts, xyz = map(np.asarray, (recorder.times, recorder.position))
            complete = bool(not v["diverged"] and v["t_end"] >= 9.999)
            goal = v.get("reached_goal_s")
            brakes = {e.split(":")[0]: float(t) for t, e in v["events"] if e.endswith(": brake")}
            w = (
                measure(xyz, ts, goal, u["crest_mm"] / 1000, u["height_mm"] / 1000, brakes)
                if complete
                else None
            )
            r = {
                "ms": ms,
                "change_s": recorder.issued,
                "complete": complete,
                "diverged": bool(v["diverged"]),
                "end_s": v["t_end"],
                "crossed": bool(v.get("crossed") or v.get("passed")),
                "sensor": report,
                "brakes": brakes,
                "goal_s": goal,
                "failure": v.get("failure"),
                "window": w,
                "design_sha256": sha(file),
            }
            r["held"] = bool(complete and accepted(r))
            if w:
                start = int(np.searchsorted(ts, goal - 1e-6))
                raw = witness(ts[start : start + 501], xyz[start : start + 501])
                r["poses"] = hashlib.sha256(raw).hexdigest()
                positions[r["poses"]] = packed(raw)
            return r

        for key, u in stock(frame).items():
            data["stock"][key] = {a: trial(u, a) for a in ("stock", "conditional")}
            print("STOCK", frame, key, flush=True)
        if passes(entry):
            for key, u in branches(frame).items():
                data["extra"][key] = trial(u, "extra")
                print("EXTRA", key, flush=True)
    check(frame, data, positions)
    emit("tick", data)
    emit("timing-poses", positions)


def check(frame, d, poses):
    gate = read(GATE)
    times = menu(gate, frame)
    ids = verify(gate)
    require(d["lock"] == {p: sha(ROOT / p) for p in FILES}, "changed tick audit")
    screen = d["screen"]
    with tempfile.TemporaryDirectory() as tmp:
        p = candidate(frame, Path(tmp))
        j = screen["judge"]
        check_binding(j, p, "ramp", 1)
        ids[frame + "/2700"] = sha(p)
        require(
            j["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json")
            and j["validate"]["ok"]
            and not j["review_critical"]
            and len(j["nudges"]) == 2
            and not any(v.get("error") for v in [j["plain"], *j["nudges"]]),
            "incomplete qualification",
        )
        require(
            screen["stops"].keys() == CHALLENGES.keys()
            and all(v["held"] == bool(v["complete"] and accepted(v)) for v in screen["stops"].values()),
            "wrong stop checks",
        )
    native, fast = stock(frame), branches(frame)
    admitted = passes(screen)
    require(
        d["stock"].keys() == native.keys() and set(d["extra"]) == (set(fast) if admitted else set()),
        "different clock subset",
    )
    used = set()

    def confirm(row, u, arm):
        e, _, _ = unpack(row["sensor"], inputs(u, "retry", times))
        q = request(e, times, early=arm != "stock")
        if arm == "extra":
            require(q in EARLY, "not an early case")
            q = EXTRA
        require(q == row["ms"] and ids[f"{frame}/{q}"] == row["design_sha256"], "changed action")
        if q < BASE:
            require(
                abs(row["change_s"] - e["frame"] / 8) < 0.001 and row["change_s"] + 0.124 <= q / 1000,
                "late edit",
            )
        else:
            require(row["change_s"] is None, "unexpected intervention")
        require(normalize(row, {**u, "frame": "B88"}, poses, used) == row, "changed evidence")
        return margin(row, u, poses)

    result = {"qualified": admitted, "stock": {}, "extra": {}, "fast_cases": len(fast)}
    for k, u in native.items():
        votes = d["stock"][k]
        require(
            set(votes) == {"stock", "conditional"}
            and votes["stock"]["sensor"] == votes["conditional"]["sensor"],
            "different stock readings",
        )
        result["stock"][k] = {
            a: {
                "ms": r["ms"],
                "frame": r["sensor"]["event"]["frame"],
                "held": r["held"],
                "strict": confirm(r, u, a),
                "qualified": r["ms"] in times,
            }
            for a, r in votes.items()
        }
    previous = read(RETRY)["runs"]
    for k, r in d["extra"].items():
        old = previous[k]["stock"]
        require(r["sensor"] == old["sensor"], "changed camera prefix")
        result["extra"][k] = {
            "held": r["held"],
            "strict": confirm(r, fast[k], "extra"),
            "previous": old["held"],
            "gain": int(r["held"]) - int(old["held"]),
        }
    require(used == poses.keys(), "unknown pose")
    return result


def replay(path=PATH, folder=FOLDER):
    d = read(path)
    require(d.keys() == FRAMES.keys(), "missing layout")
    result = {}
    for frame, r in d.items():
        p = folder / (frame + ".json")
        require(r["sha256"] == sha(p), "different capture")
        result[frame] = check(frame, r["data"], read(p))
    return result


def merge(folder):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        rows = {}
        for name in FRAMES:
            p = folder / ("timing-poses-" + name.lower() + ".json")
            data = read(folder / ("tick-" + name.lower() + ".json"))
            rows[name] = {"sha256": sha(p), "data": data}
            deposit(root / (name + ".json"), p.read_bytes())
        deposit(root / PATH.name, encode(rows) + b"\n")
        results = replay(root / PATH.name, root)
        for name in FRAMES:
            deposit(FOLDER / (name + ".json"), (root / (name + ".json")).read_bytes())
        deposit(PATH, (root / PATH.name).read_bytes())
    return results


def report(out):
    results = replay()
    save(out / "tick-results.json", results)
    print(
        "TICK",
        digest(results),
        [
            (n, r["qualified"], len(r["extra"]), sum(t["gain"] for t in r["extra"].values()))
            for n, r in results.items()
        ],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--frame", choices=FRAMES)
    g.add_argument("--merge", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/tick-report")
    args = p.parse_args()
    if args.frame:
        acquire(args.frame)
    else:
        if args.merge:
            merge(args.merge)
        report(args.out)
