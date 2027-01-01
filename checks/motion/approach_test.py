"""Causal arrival experiment. Every camera policy uses the same isolated pixel reader."""

from __future__ import annotations

import argparse
import hashlib
import subprocess

import numpy as np

from checks.containment import WHEELS, accepted, measure
from checks.motion.approach_gate import BASE, FRAMES, GATE, machine, menu, verify
from checks.motion.beam_test import BOUNDS, build, config, packed, witness
from checks.motion.brake import shuffled
from checks.motion.mount_test import make_item
from checks.motion.preload_test import FILES, Isolated, View, unpack
from checks.motion.records import emit
from forge.io import ROOT, digest, read, require, sha
from forge.repair.approach import EARLY, attempts, request
from forge.repair.chassis import HERE

ANGLES = (187, 207, 226, 308, 318, 347)
ARMS = ("repeat", "direct", "stock", "conditional", "fixed")
LIVE = ("stock", "conditional")
FIRST = HERE / "approach-first.json"
RETRY = HERE / "approach-retry.json"
SOURCES = (
    *FILES,
    "forge/repair/approach.py",
    "checks/motion/approach_gate.py",
    "checks/motion/approach_test.py",
    "checks/motion/beam_record.py",
    "checks/motion/preload_report.py",
    "checks/motion/passage_report.py",
    "study/motion/APPROACH_PLAN.md",
    "study/motion/approach-gate.json",
)


def settings():
    cases = {}
    for angle in ANGLES:
        values = shuffled(12, "approach-v1/" + str(angle), [b for b in BOUNDS for _ in range(2)])
        for index, pair in enumerate(values):
            template = make_item(angle, "D112", index, pair)
            for name, (f, r) in FRAMES.items():
                cases[f"{angle}/{index:02}/{name}"] = {**template, "frame": name, "span_mm": f - r}
    return cases


def plan(gate):
    return {k: v for k, v in settings().items() if BASE in menu(gate, v["frame"])}


def freeze(gate):
    return {
        "sources": {s: sha(ROOT / s) for s in SOURCES},
        "all": digest(settings()),
        "admitted": digest(plan(gate)),
        "times": {n: list(menu(gate, n)) for n in FRAMES},
        "physical_trials": 0,
        "physical_pass": None,
    }


def jobs(stage):
    return ANGLES if stage == "first" else tuple(a * 10 + i for a in ANGLES for i in (0, 1))


def belongs(stage, job, item):
    angle = round(item["angle"] * 10)
    return job == (angle if stage == "first" else angle * 10 + item["index"] // 6)


def inputs(item, stage, times):
    return {
        "camera": config(item, stage)["bare"],
        "mode": "first" if stage == "first" else "guard",
        "times": list(times),
    }


class Capture(View):
    """Reuse one exposure clock. An early edit replaces the pending request within the same tick."""

    def __init__(self, sim, item, stage, action, times):
        use_camera = stage == "first" or action in LIVE
        # The fixed view constructs the correct camera without importing P-drive times.
        super().__init__(sim, item, stage, "fixed", film=use_camera)
        self.frames = None
        self.conditional = action == "conditional"
        if use_camera:
            self.active = True
            self.params = inputs(item, stage, times)
            self.mode = self.params["mode"]
            self.worker = Isolated(self.params)

    def append(self, pose):
        pending = self.conditional and self.worker.choice is None
        super().append(pose)
        if not pending or self.worker.choice is None:
            return
        event = self.worker.choice
        ms = request(event, self.params["times"], early=True)
        if ms == event["ms"]:
            return
        t = pose["t"]
        last = self.sim.design.motor_program[-1]
        require(
            ms in EARLY
            and ms < event["ms"]
            and t + 0.124 <= ms / 1000
            and self.sim._fired == {0}
            and last["t"] == event["ms"] / 1000,
            "early comparison outside the causal window",
        )
        last["t"] = ms / 1000
        self.issued = round(float(t), 6)


def trial(home, item, stage, action, times, film=None):
    name = item["frame"]
    initial = BASE if action in LIVE else action
    require(initial in times or initial == 2400, "unplanned fixed comparison")
    sim = build(machine(name, initial, home / "start"), item, stage)
    sink = Capture(sim, item, stage, action, times)
    if film:
        require(sink.active, "a comparison movie requires a camera")
        sink.frames = []
    sim.record = sink
    try:
        result = sim.run(t_max=10.0, fps=200, stop_on_result=False)
    finally:
        sink.close()
    obs = sink.receipt()
    ms = request(obs["event"], times, early=action == "conditional") if action in LIVE else initial
    path = machine(name, ms, home / "end")
    require(sim.design.motor_program == read(path)["motor_program"], "mismatched effective file")
    if film:
        from checks.motion.online import record_movie

        record_movie(film, sink.frames)
    complete = bool(not result["diverged"] and result["t_end"] >= 9.999)
    goal = result.get("reached_goal_s")
    brakes = {e.split(":")[0]: float(t) for t, e in result["events"] if e.endswith(": brake")}
    ts, xyz = np.asarray(sink.times), np.asarray(sink.position)
    require((not complete and not len(ts)) or xyz.shape[1:] == (len(WHEELS), 3), "wrong wheel record")
    window = (
        measure(xyz, ts, goal, item["crest_mm"] / 1000, item["height_mm"] / 1000, brakes)
        if complete
        else None
    )
    raw = None
    if window:
        begin = int(np.searchsorted(ts, goal - 1e-6))
        raw = witness(ts[begin : begin + 501], xyz[begin : begin + 501])
    row = {
        "initial_ms": initial,
        "ms": ms,
        "design_sha256": sha(path),
        "change_s": sink.issued,
        "sensor": obs,
        "complete": complete,
        "end_s": result["t_end"],
        "diverged": bool(result["diverged"]),
        "crossed": bool(result.get("crossed") or result.get("passed")),
        "failure": result.get("failure"),
        "window": window,
        "goal_s": goal,
        "brakes": brakes,
    }
    row["held"] = bool(complete and accepted(row))
    return row, raw


def run(stage, job, home):
    require(job in jobs(stage), "wrong block")
    gate = read(GATE)
    data = {"lock": freeze(gate), "programs": verify(gate), "runs": {}}
    traces = {}
    if stage == "retry":
        require(
            subprocess.check_output(["git", "show", "HEAD:study/motion/approach-first.json"], cwd=ROOT)
            == FIRST.read_bytes(),
            "commit first decisions before restarting",
        )
        prior = read(FIRST)
        require(prior["lock"] == data["lock"] and prior["programs"] == data["programs"], "changed protocol")
        data["first_sha256"] = sha(FIRST)
    for key, item in plan(gate).items():
        if not belongs(stage, job, item):
            continue
        times = menu(gate, item["frame"])
        if stage == "retry":
            first = prior["runs"][key]
            if first["held"]:
                continue
            event, _, _ = unpack(first["sensor"], inputs(item, "first", times))
            actions = attempts(event, times)
            require(first["actions"] == actions, "changed requests")
        else:
            actions = {"first": BASE}
        cache = {}
        group = {}
        for arm, act in actions.items():
            if act not in cache:
                row, raw = trial(home / key / arm, item, stage, act, times)
                if raw is not None:
                    token = hashlib.sha256(raw).hexdigest()
                    traces[token] = packed(raw)
                    row["poses"] = token
                cache[act] = row
            group[arm] = cache[act]
        if stage == "first":
            group = group["first"]
            group["actions"] = attempts(group["sensor"]["event"], times)
        data["runs"][key] = group
        print("OBSERVED", stage, key, len(traces), flush=True)
    emit("approach-" + stage, data)
    emit("centre-" + stage, traces)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["first", "retry"])
    p.add_argument("--job", type=int, required=True)
    args = p.parse_args()
    run(args.stage, args.job, ROOT / "out" / ("approach-" + args.stage) / str(args.job))
