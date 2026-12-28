"""Budget-matched virtual build study. Never use these outcomes as real-world labels."""

from __future__ import annotations

import copy
import math
from pathlib import Path
from random import Random

from .design import Build, draft, inspect
from .evidence import SPLIT
from .evaluate import ARMS, compare_policies
from .io import ROOT, STUDY, digest, read, require, save, sha
from .judge import check_binding
from .physics import Conditions, ensemble, record, simulate, terrain
from .search import projected, propose


def approved(folder):
    """Compile each program before reading the cached judge. No nearest-neighbor matching."""
    task = read(ROOT / "examples/task.json")
    official = read(STUDY / "shortlist.json")["verdicts"]
    parent = read(STUDY / "baseline.json")["verdicts"]["pair"]
    controls = {}
    for width in (96, 112):
        for phase in (0, 1, 2):
            build = Build("pair", width, "8:24")
            key = f"{build.key}-p{phase}"
            commands, start = propose(build, build.compile(), task, phase)
            path = draft(build, commands, start, Path(folder) / f"{key}.json")
            if phase == 0 and width == 96:
                original = ROOT / "examples/pair.json"
                require(read(path) == read(original), "program equivalence failed")
                path = original
                verdict = parent
            else:
                verdict = official[key]
            check_binding(verdict, path, "ramp", 1)
            require(verdict["passed"], "not an official pass")
            report = inspect(path, task)
            require(report["ok"] and not report["warnings"], "non-matching fabrication rules")
            model = projected(path, build)
            controls[key] = {
                "program": commands,
                "model": model,
                "course": terrain("ramp", 1, model, start),
                "sha256": sha(path),
                "width": width,
                "phase": phase,
                "official_s": verdict["plain"]["time_s"],
            }
    return controls


def capture(outcome, item, condition):
    """A virtual 8 Hz orthographic camera. Only measured, quantized features leave the oracle."""
    trajectory = outcome["trace"]
    # 200 pixels per metre. The board threshold is a visible stripe; the robot
    # is tracked at its centre. No access to latent physics parameters at decision time.
    frames = [
        trajectory[round(i * 0.125 / 0.020)] for i in range(1 + int((len(trajectory) - 1) * 0.020 / 0.125))
    ]
    pixels = [round(s["x_m"] * 200) for s in frames]
    x = [v / 200 for v in pixels]
    hit = item["course"][0][1] + item["model"]["back"]
    pitch = max(abs(round(math.degrees(s["pitch_rad"]))) for s in frames)
    approach = next((i for i, position in enumerate(x) if position >= 0.20), 80)
    if outcome["passed"]:
        tag = "pass"
    elif pitch >= 60:
        tag = "tip"
    elif max(x) > hit + 0.05:
        tag = "long"
    elif max(x) > hit - 0.12:
        tag = "short"
    else:
        tag = "blocked"
    # The separate assay is a synthetic no-load measurement, hidden until purchase.
    assay = "weak" if condition.power < 0.91 else "strong" if condition.power > 1.035 else "normal"
    return {
        "passed": outcome["passed"],
        "camera": tag,
        "approach_frame": approach,
        "assay": assay,
        "reason": outcome["reason"],
        "track_px": pixels,
        "work_J": outcome["positive_work_J"],
    }


def generate_bank(controls, environments):
    """Batch the offline oracle once. Each arm receives only the observations it pays for."""
    records = []
    index = []
    for name, (condition, lip, edge) in environments.items():
        for key, item in controls.items():
            extent, segments = copy.deepcopy(item["course"])
            extent[5] += edge
            segments[-1][2] += edge
            segments[1][3] += lip
            segments[2][1] += lip
            records.append(record(item["model"], [extent, segments], item["program"], condition, trace=True))
            index.append((name, key, condition))
    outcomes = simulate(records)
    result = {name: {} for name in environments}
    for (name, key, condition), outcome in zip(index, outcomes, strict=True):
        require(outcome["reason"] != "underresolved", "underresolved trial, refine the integration")
        result[name][key] = capture(outcome, controls[key], condition)
    return result


def environments(cfg):
    prior = {f"prior-{i}": (c, 0.0, 0.0) for i, c in enumerate(ensemble(cfg["prior_seed"], 32))}
    test = {}
    for name, (grip, power, drag, delay, shift, lip, edge) in cfg["worlds"].items():
        for seed in SPLIT["seeds"]:
            rng = Random(f"{cfg['test_seed']}:{name}:{seed}")
            world = Conditions(
                grip=grip + rng.uniform(-0.025, 0.025),
                power=power + rng.uniform(-0.022, 0.022),
                drag=drag + rng.uniform(-0.003, 0.003),
                delay=delay + rng.uniform(-0.012, 0.012),
                shift=shift + rng.uniform(-0.002, 0.002),
                compliance=rng.uniform(0.001, 0.03),
            )
            test[f"{name}/{seed}"] = (world, lip, edge)
    return prior, test


def posterior(bank, observed, first):
    # Tolerate mismatch in camera classification and arrival times; retain support
    # for a simulator that fails to reproduce the field observation.
    weights = {}
    for world, rows in bank.items():
        trial = rows[first]
        likelihood = 1 if trial["camera"] == observed["camera"] else 0.12
        if trial["passed"]:
            likelihood *= 0.1
        distance = abs(trial["approach_frame"] - observed["approach_frame"])
        weights[world] = likelihood * (0.1 + 0.9 * math.exp(-min(distance, 16) / 3))
    z = sum(weights.values())
    return {k: v / z for k, v in weights.items()}


def best(remaining, weights, bank):
    scores = {
        candidate: sum(w * bank[i][candidate]["passed"] for i, w in weights.items())
        for candidate in remaining
    }
    key = max(scores, key=scores.get)
    return key, scores[key]


def updated(weights, bank, first, assay):
    # Assume 90% categorical reliability; the other two bins split the remaining probability.
    w = {k: v * (0.90 if bank[k][first]["assay"] == assay else 0.05) for k, v in weights.items()}
    total = sum(w.values())
    return total, {k: v / total for k, v in w.items()}


def adapt(remaining, bank, first, observation, fee=0.2):
    """Compare local redesign, correcting predictive weights and a new measurement.

    Loss units are one failed build and an additional two units for an unsolved
    task. A measurement can only help by changing the next selected program.
    """
    distribution = posterior(bank, observation, first)
    unconditioned = dict.fromkeys(bank, 1 / len(bank))
    naive = best(remaining, unconditioned, bank)[0]
    candidate, current = best(remaining, distribution, bank)
    value, actions = 0.0, {}
    for label in ("weak", "normal", "strong"):
        chance, weights = updated(distribution, bank, first, label)
        selected, prob = best(remaining, weights, bank)
        value += chance * prob
        actions[label] = selected
    voi = 3 * (value - current)
    action = "measure" if voi > fee else ("correct" if candidate != naive else "revise")
    return {
        "action": action,
        "prior_choice": naive,
        "posterior_choice": candidate,
        "value_of_assay": voi,
        "choices_after_assay": actions,
        "estimated_pass": current,
        "effective_worlds": 1 / sum(v * v for v in distribution.values()),
    }


class Camera:
    """Reveal one clip per build and at most one separate reading."""

    def __init__(self, row, limits):
        self._row = row
        self.limits = limits
        self.history = []
        self.readings = 0
        self.cost = 0

    def build(self, key):
        require(
            key not in self.history and len(self.history) < self.limits["experiments"],
            "duplicate trial or build limit",
        )
        require(self.cost + 1 <= self.limits["units"] + 1e-9, "cost overrun")
        self.history.append(key)
        self.cost += 1.0
        return {k: self._row[key][k] for k in ("passed", "camera", "approach_frame", "track_px")}

    def assay(self):
        require(self.history and self.readings < self.limits["extra_measurements"], "no assay credit")
        require(self.cost + 0.2 <= self.limits["units"] + 1e-9, "measurement overrun")
        self.cost += 0.2
        self.readings += 1
        return self._row[self.history[-1]]["assay"]


def run_arm(arm, candidates, prior, camera, seed):
    require(arm in ARMS, "unknown arm")
    menu = sorted(candidates)
    Random(seed).shuffle(menu)
    weights = dict.fromkeys(prior, 1 / len(prior))
    first = best(menu, weights, prior)[0] if arm == "learned" else menu[0]
    seen = camera.build(first)
    events, advice = [], {}
    if not seen["passed"]:
        remaining = [k for k in menu if k != first]
        if arm == "learned":
            advice = adapt(remaining, prior, first, seen)
            events.append(advice["action"])
            next_key = advice["posterior_choice"]
            if advice["action"] == "measure":
                reading = camera.assay()
                next_key = advice["choices_after_assay"][reading]
                advice["reading"] = reading
        elif arm == "direct":
            events.append("revise")
            # Short or stalled: longer full-power interval. Long: early taper.
            # Tipping: prefer a wider axle spacing. Stable tie order is shared.
            tag = seen["camera"]

            def edit(k):
                v = candidates[k]
                if tag == "tip":
                    return v["width"], v["phase"] == 1
                target = 2 if tag == "long" else (0 if tag == "blocked" else 1)
                return v["phase"] == target, v["width"] != candidates[first]["width"]

            next_key = max(remaining, key=edit)
        else:
            next_key = remaining[0]
        seen = camera.build(next_key)
    n = len(camera.history)
    return {
        "arm": arm,
        "seed": seed,
        "level": 1,
        "menu": menu,
        "tries": camera.history,
        "experiments": n,
        "success": seen["passed"],
        "waste": n - int(seen["passed"]),
        "requests": camera.readings,
        "cost": camera.cost,
        "actions": events,
        "advice": advice,
    }


def run_study(folder):
    folder = Path(folder)
    cfg = read(STUDY / "WORLDS.json")
    controls = approved(folder / "virtual")
    prior_env, test_env = environments(cfg)
    limits = cfg["resource_caps"]
    require(
        len(controls) == limits["loaded_proposals"]
        and len(controls) * 3 == limits["official_trajectories"]
        and len(controls) * len(prior_env) == limits["prior_trajectories"],
        "unmatched budgets",
    )
    prior = generate_bank(controls, prior_env)
    print("Calibration bank complete", flush=True)
    test = generate_bank(controls, test_env)
    # The prior never sees test trajectories. Log the full oracle for independent replay.
    episodes = []
    for name, readings in test.items():
        bench, seed = name.split("/")
        for arm in ARMS:
            episode = run_arm(arm, controls, prior, Camera(readings, limits), int(seed))
            episodes.append({"bench": bench, **episode})
    oracle = {"prior": prior, "test": test, "controls": controls}
    save(folder / "oracle.json", oracle)
    return {
        "scope": "simulated alternate physics only",
        "candidate_hashes": {k: v["sha256"] for k, v in controls.items()},
        "inputs": sha(STUDY / "WORLDS.json"),
        "oracle_digest": digest(oracle),
        "allocated": limits,
        "unique_virtual_runs": (len(prior) + len(test)) * len(controls),
        "episodes": episodes,
        **compare_policies(episodes),
    }
