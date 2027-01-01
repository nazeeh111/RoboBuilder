"""Choose a common, tested drive for all compatible drawings. Never read challenge outcomes."""

from __future__ import annotations

import math
import tempfile
from collections import Counter
from itertools import combinations
from pathlib import Path

from checks.motion.preload_gate import AXLES, BASE, GATE, approved, machine
from forge.design import check_input, inspect
from forge.io import read, require, sha
from forge.repair.chassis import HERE
from robobuilder.core.obstacles import final_ramp_geometry

BANK = HERE / "commission-screen.json"
ANGLES = (224, 278, 306)
PROGRAMS = {"keep": 3050, "early": 2750, "camera": "guard"}
DIMS = ("rise", "crest")
FRAMES = tuple(AXLES)


def drawing(n):
    require(type(n) is int and 180 <= n <= 350, "use nominal angles within 18 to 35 degrees in tenths")
    v = final_ramp_geometry(n / 10)
    return {
        "nominal_deg": n / 10,
        "actual_deg": v["slope_deg"],
        "rise_mm": round(1000 * v["rise_m"], 3),
        "crest_mm": round(1000 * v["plateau_x_m"], 3),
    }


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def prepare(request):
    require(
        type(request) is dict
        and set(request) == {"bench", "level", "inventory", "max_parts", "max_mass_g", "drawing", "budget"},
        "use the landing task fields, including a drawing, inventory and simulation budget",
    )
    d = request["drawing"]
    stock = check_input({k: v for k, v in request.items() if k != "drawing"})
    require(stock["bench"] == "ramp" and stock["level"] == 1, "the camera kit uses Ramp 1")
    require(
        type(d) is dict
        and set(d)
        == {"nominal_deg", "landing_mm", "surface", "rise_mm", "crest_mm", "rise_error_mm", "crest_error_mm"}
        and d["landing_mm"] == 352
        and d["surface"] == "rubber_mat",
        "use the 352 mm rubber-mat ramp drawing",
    )
    guesses = d["nominal_deg"]
    require(type(guesses) is list and 1 <= len(guesses) <= 12, "list one to twelve possible nominal angles")
    angles = []
    for x in guesses:
        require(
            number(x) and 18 <= x <= 35 and abs(round(x * 10) - x * 10) < 1e-8,
            "give nominal angles in tenths of a degree",
        )
        angles.append(round(x * 10))
    require(len(angles) == len(set(angles)), "repeated angle")
    fit = {a: drawing(a) for a in sorted(angles)}
    for axis in DIMS:
        value, error = d[axis + "_mm"], d[axis + "_error_mm"]
        require(
            number(error) and 0 <= error <= 50 and (value is None or number(value) and 0 <= value <= 1000),
            "supply measurements and their bounded error in millimetres",
        )
        if value is not None:
            fit = {a: r for a, r in fit.items() if abs(r[axis + "_mm"] - value) <= error + 1e-8}
    return stock, fit


def supply(stock, source_sha=None):
    available = {}
    current = None
    gate = read(GATE)
    with tempfile.TemporaryDirectory() as tmp:
        for f in FRAMES:
            _, path = machine(f, BASE, Path(tmp) / f)
            identity = sha(path)
            if source_sha == identity:
                current = f
            used = Counter(v["part"] for v in read(path)["parts"])
            missing = {
                k: qty - stock["inventory"].get(k, 0)
                for k, qty in used.items()
                if qty > stock["inventory"].get(k, 0)
            }
            report = inspect(
                path,
                {
                    **stock,
                    "inventory": check_input(
                        {**stock, "inventory": "upstream", "max_parts": 400, "max_mass_g": 3000}
                    )["inventory"],
                    "max_parts": 400,
                    "max_mass_g": 3000,
                },
            )
            require(report["ok"] and not report["warnings"], "unsupported assembly")
            mass = round(report["stats"]["mass_g"], 3)
            count = sum(used.values())
            require(
                identity == gate[f][str(BASE)]["judge"]["sha256"] and {2750, BASE} <= set(approved(gate, f)),
                "reference program missing",
            )
            available[f] = {
                "source_sha256": identity,
                "parts": count,
                "missing": missing,
                "mass_g": mass,
                "fits": not missing and count <= stock["max_parts"] and mass <= stock["max_mass_g"],
            }
    require(source_sha is None or current is not None, "use the exact P88 or P96 starting file")
    return available, current


def task_plan(request, source_sha=None):
    stock, match = prepare(request)
    parts, current = supply(stock, source_sha)
    frames = [f for f in FRAMES if parts[f]["fits"]]
    count = len(frames) * len(match) * len(PROGRAMS) * 3
    out = {
        "format": "commission-1",
        "physical_pass": None,
        "dry_only": True,
        "matches": {str(k): v for k, v in match.items()},
        "parts": parts,
        "installed": current,
        "checks_needed": count,
        "selected": None,
        "checks": {},
        "measurement": None,
    }
    if not match:
        return {
            **out,
            "action": "stop",
            "why": "No declared drawing matches the measured bounds. Recheck the panel foot and top of the landing.",
        }
    if not frames:
        return {
            **out,
            "action": "stop",
            "why": "Neither assembly fits the parts, count or mass limit. Review the exact shortages.",
        }
    if count > stock["budget"]:
        return {
            **out,
            "action": "stop",
            "why": f"The full comparison needs {count} trials. Narrow the drawing options or change the stated budget.",
        }
    return out


def measurement(d, match, solutions):
    choices = []
    for axis in DIMS:
        if d[axis + "_mm"] is not None:
            continue
        err = d[axis + "_error_mm"]
        spans = {
            a: [round(v[axis + "_mm"] - err, 6), round(v[axis + "_mm"] + err, 6)] for a, v in match.items()
        }

        def apart(a, b, spans=spans):
            return spans[a][1] < spans[b][0] or spans[b][1] < spans[a][0]

        pairs = sum(apart(a, b) and solutions[a] != solutions[b] for a, b in combinations(spans, 2))
        resolved = [a for a in match if set.intersection(*(solutions[b] for b in match if not apart(a, b)))]
        if pairs and resolved:
            choices.append((pairs, len(resolved), axis, spans, resolved))
    if not choices:
        return None
    pairs, _, axis, spans, good = max(choices, key=lambda item: item[:2])
    return {
        "axis": axis,
        "error_mm": d[axis + "_error_mm"],
        "ranges_mm": spans,
        "separates": pairs,
        "guaranteed_options": good,
    }


def decide(request, preflight, results):
    if preflight.get("action"):
        return preflight
    match = preflight["matches"]
    current = preflight["installed"]
    feasible = {s: set() for s in match}
    board = {}
    for frame, q in preflight["parts"].items():
        if not q["fits"]:
            continue
        for mode in PROGRAMS:
            key = frame + "/" + mode
            panel = {}
            for a in match:
                trials = results[a][frame][mode]
                require(len(trials) == 3, "incomplete screen")
                passes = sum(t["held"] for t in trials)
                strict = sum(t["strict"] for t in trials)
                clearance = min((t["margin"] for t in trials if t["margin"] is not None), default=None)
                require(0 <= strict <= passes <= 3, "incorrect screen counts")
                panel[a] = {"passes": passes, "strict": strict, "min_margin_mm": clearance, "tests": trials}
                if strict == 3:
                    feasible[a].add(key)
            board[key] = panel
    common = set.intersection(*feasible.values())
    plan = {**preflight, "checks": board, "solutions": {a: sorted(v) for a, v in feasible.items()}}
    if common:

        def rank(key):
            f, m = key.split("/")
            clearance = min(r["min_margin_mm"] for r in board[key].values())
            return (bool(current and f != current), m == "camera", m == "early", -clearance, key)

        winner = min(common, key=rank)
        f, _ = winner.split("/")
        return {
            **plan,
            "action": "compare",
            "selected": winner,
            "why": f"All {3 * len(match)} matched tests held with extra final margin. Review the {f} kit and the selected dry program.",
        }
    ask = measurement(request["drawing"], match, feasible)
    if ask:
        which = (
            "vertical height from floor to landing"
            if ask["axis"] == "rise"
            else "horizontal distance from panel foot to landing"
        )
        return {
            **plan,
            "action": "measure",
            "measurement": ask,
            "why": f"Measure the {which} within {ask['error_mm']} mm. A layout must clear every remaining option.",
        }
    return {
        **plan,
        "action": "stop",
        "why": "No common plan cleared all holds and margins. Do not spend another build on these choices.",
    }
