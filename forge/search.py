"""Budgeted morphology and control search. Screen in C++, certify separately in MuJoCo."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from random import Random

from .design import check_input, draft, grammar, inspect, schedule
from .io import ROOT, STUDY, digest, read, require, save, sha
from .physics import SCREENS, Conditions, ensemble, profile, record, simulate, terrain


def fit_projection():
    """Fit only the cheap model to one development *simulation*. No field-data inference."""
    reference = ROOT / "examples/pair.json"
    baseline = read(STUDY / "baseline.json")["verdicts"]["pair"]
    require(baseline["sha256"] == sha(reference), "baseline changed")
    model = profile(reference)
    ramp = terrain("ramp", 1, model)
    factors = [i / 100 for i in range(55, 101)]
    # Extend the command for calibration so the response is not censored at the brake.
    runs = simulate([record({**model, "omega": model["omega"] * k}, ramp, schedule(4.0)) for k in factors])
    feasible = [(k, x["reach_s"]) for k, x in zip(factors, runs) if x["reach_s"] >= 0]
    require(feasible, "projection could not reach the reference goal")
    target = baseline["plain"]["time_s"]
    best, time = min(feasible, key=lambda pair: abs(pair[1] - target))
    return {
        "parameter": "effective wheel speed factor",
        "factor": best,
        "reach_s": time,
        "target_s": target,
        "source": "ramp-l1-opus nominal MuJoCo",
        "design_sha256": sha(reference),
        "simulations": len(runs),
        "scope": "Two L motors with 8:24 gearing. Numerical alignment only.",
    }


def projected(path, build):
    model = profile(path)
    if build.family == "pair" and build.gears == "8:24":
        fit = read(STUDY / "projection.json")
        require(fit["design_sha256"] == sha(ROOT / "examples/pair.json"), "stale calibration")
        model["omega"] *= fit["factor"]
    return model


def propose(build, plan, request, phase):
    """Open-loop launch, cruise, landing and brake. Phase zero reproduces the template."""
    if phase == 0:
        return plan["motor_program"], plan.get("start_gap_mm")
    base = {"pair": 2.59, "twin": 3.50, "chain": 4.0, "comet": 3.50}[build.family]
    if build.family == "pair":
        base *= {"8:24": 1.0, "12:20": 0.62, "16:16": 0.45}[build.gears]
        base += (build.wheelbase_mm - 96) * 0.002
    course = request["bench"]
    if course != "ramp":
        base *= {
            "steps": 1.0,
            "bumps": 1.15,
            "gap": 0.65,
            "wall": 0.42,
            "gap_drop": 0.65,
            "seesaw": 0.85,
            "bridge": 1.25,
        }[course]
    elif request["level"] > 1:
        base *= 1.18
    # Tapering the last section trades extra approach time for less overshoot.
    index = (phase - 1) % 5
    t = round(base * (1 + (phase // 6) * 0.06), 2)
    boost = min(0.20, round(0.2 * t, 2))
    if index == 0:
        commands = schedule(t + 0.12, 4, boost)
    elif index == 1:
        commands = schedule(t + 0.20)
        commands.insert(-1, {"t": round(0.85 * t, 2), "motor": "all", "level": 4})
    elif index == 2:
        commands = schedule(t + 0.06, 5, boost)
        commands.insert(-1, {"t": round(0.83 * t, 2), "motor": "all", "level": 5})
    elif index == 3:
        commands = schedule(t - 0.09)
    else:
        commands = schedule(t + 0.34)
        commands.insert(-1, {"t": round(0.75 * t, 2), "motor": "all", "level": 4})
    return commands, (20, 30, 18, 15, 40)[index]


def rank(item, objective):
    stat, m = item["constraints"]["stats"], item["stress"]
    tie = (
        -stat["mass_g"] if objective == "light" else -m["reach_s"] if objective == "fast" else -m["overruns"]
    )
    return (
        m["nominal_pass"],
        objective == "robust" and item.get("stop_screen_winner", False),
        m["passes"],
        tie,
        -len(item["constraints"]["warnings"]),
        m["nominal_stop_margin_m"],
        -stat["n_parts"],
    )


def screen(request, folder, *, engine=None, admitted=None):
    request = check_input(request)
    require(request["bench"] in SCREENS, "use the catalog command for non-planar courses")
    folder = Path(folder)
    trials = list(ensemble(request["seed"], request["scenarios"]))
    candidates, rejected, seen, profiles = [], [], set(), {}
    queue = list(admitted if admitted is not None else grammar())
    Random(request["seed"]).shuffle(queue)
    for build in queue:
        template = draft(build, None, None, folder / "templates" / (build.key + ".json"))
        report = inspect(template, request)
        if not report["ok"]:
            rejected.append({"key": build.key, "errors": report["errors"]})
            continue
        profiles[build.key] = projected(template, build)
    pool = [build for build in queue if build.key in profiles]
    blacklist = set(request["exclude"])
    rows = []
    # Keep the fixed study replays untouched. On the development ramp only,
    # offer the long-horizon selection within the ordinary proposal budget.
    from .landing import source as landing_source

    picked = None
    if (request["bench"], request["level"], request["objective"]) == ("ramp", 1, "robust"):
        picked = landing_source()["selected"]
    for phase in range(-1 if picked else 0, 1 + request["budget"]):
        if not pool or len(candidates) >= request["budget"]:
            break
        for build in pool:
            if len(candidates) >= request["budget"]:
                break
            if phase == -1:
                if not picked.startswith(build.key + "-"):
                    continue
                from .package import named_spec

                key = picked
                if key in blacklist or build.key in blacklist:
                    continue
                _, seed = named_spec(key, folder / "seed")
                body = read(seed)
                prog, gap = body["motor_program"], body.get("start_gap_mm")
            else:
                key = f"{build.key}-p{phase}"
                if key in blacklist or build.key in blacklist:
                    continue
                prog, gap = propose(build, build.compile(), request, phase)
            fingerprint = digest([build.key, prog, gap])
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            path = draft(build, prog, gap, folder / "candidates" / (key + ".json"))
            if phase == -1:
                require(
                    sha(path) == landing_source()["screen"][key]["nominal"]["design_sha256"],
                    "drift in the selected stopping program",
                )
            report = inspect(path, request)
            if not report["ok"]:
                rejected.append({"key": key, "errors": report["errors"]})
                continue
            model = profiles[build.key]
            course = terrain(request["bench"], request["level"], model, gap)
            rows.extend(record(model, course, prog, w) for w in trials)
            candidates.append(
                {
                    "key": key,
                    "family": build.family,
                    "wheelbase_mm": build.wheelbase_mm,
                    "gears": build.gears,
                    "phase": phase,
                    "stop_screen_winner": phase == -1,
                    "constraints": report,
                    "path": path.relative_to(folder).as_posix(),
                    "model": model,
                    "course": course,
                    "program": prog,
                }
            )
    results = simulate(rows, engine)
    for i, item in enumerate(candidates):
        group = results[i * len(trials) : (i + 1) * len(trials)]
        counts = Counter(w["reason"] for w in group)
        m, nom = item["model"], group[0]
        extent = item["course"][0]
        margin = min(
            nom["final_margin_m"], extent[5] - extent[1] - nom["final_margin_m"] - m["back"] - m["front"]
        )
        item["stress"] = {
            "passes": counts["pass"],
            "count": len(group),
            "outcomes": dict(counts),
            "nominal_pass": nom["passed"],
            "overruns": counts["overrun"],
            "nominal_stop_margin_m": round(margin, 6),
            "reach_s": nom["reach_s"],
            "nominal": nom,
            "pass_mask": "".join("1" if w["passed"] else "0" for w in group),
        }
    candidates.sort(key=lambda c: rank(c, request["objective"]), reverse=True)
    winner = next((c["key"] for c in candidates if c["stress"]["nominal_pass"]), None)
    result = {
        "task": request,
        "source_sha256": sha(ROOT / "native/terrain.cpp"),
        "choice": winner,
        "candidates": candidates,
        "rejected": rejected,
        "simulations": len(results),
        "state": "screened" if winner else "no_feasible_pass",
    }
    save(folder / "screen.json", result)
    return result


def verify_convergence(item, *, engine=None):
    steps = (0.002, 0.001, 0.0005, 0.00025)
    rows = simulate(
        [record(item["model"], item["course"], item["program"], Conditions(dt=dt)) for dt in steps], engine
    )
    valid = all(row["passed"] for row in rows[-3:])
    times = [w["reach_s"] for w in rows[-3:]]
    margins = [w["final_margin_m"] for w in rows[-3:]]
    return {
        "runs": [{"dt_s": dt, **r} for dt, r in zip(steps, rows)],
        "stable": valid and max(times) - min(times) <= 0.05 and max(margins) - min(margins) <= 0.02,
    }
