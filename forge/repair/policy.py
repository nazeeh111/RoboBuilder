"""A pure repair decision. Inputs are the build, task, possible edits and visible motion.

There are no filesystem, simulation, network or experiment-ID interfaces here.
Each forecast row comes from an earlier development set or a separate planner.
"""

from __future__ import annotations

import itertools
import math

from forge.io import require
from forge.repair.video import HORIZON, Observation, summarize

ARMS = ("unguided", "direct", "coarse", "before", "after", "motion")
ARM_NAMES = {
    "unguided": "Next program",
    "direct": "Direct video",
    "coarse": "Cue and frame",
    "before": "Approach only",
    "after": "End motion only",
    "motion": "Full motion",
}


def duration(item):
    events = item["program"]
    return sum((b["t"] - a["t"]) * (a["level"] / 7) ** 0.87411069 for a, b in itertools.pairwise(events))


def edits(first, item):
    parts = sum(max(0, n - first["bill"].get(k, 0)) for k, n in item["bill"].items())
    previous = {e["t"]: e["level"] for e in first["program"]}
    current = {e["t"]: e["level"] for e in item["program"]}
    changes = sum(previous.get(t) != current.get(t) for t in previous.keys() | current.keys())
    return (
        int(first["hardware"] != item["hardware"]),
        parts,
        abs(first["model"]["base"] - item["model"]["base"]),
        int(first["gap"] != item["gap"]),
        changes,
        abs(first["brake"] - item["brake"]),
    )


def view(xs, threshold):
    """Features at a common 8 Hz clock. Arrival time is deliberately quantized."""
    frame = next((i for i, v in enumerate(xs) if v >= 40), 80)
    peak = max(xs)
    cue = 1 if peak > threshold + 10 else 0 if peak > threshold - 24 else -1
    # Approach-only samples stop at 2 s, before every brake in the supported library.
    early = tuple(xs[min(i, len(xs) - 1)] for i in (4, 8, 10, 12, 14, 16))
    tail = (peak, xs[-1], peak - xs[-1])
    return frame, cue, early, tail


def distance(a, b, mode):
    if mode == "coarse":
        return min(12, abs(a[0] - b[0])) ** 2 + (4 if a[1] != b[1] else 0)
    before = sum((x - y) ** 2 for x, y in zip(a[2], b[2], strict=True)) / 6
    if mode == "before":
        return before
    end = sum((x - y) ** 2 for x, y in zip(a[3], b[3], strict=True)) / 3
    if mode == "after":
        return end
    require(mode == "motion", "bad observation type")
    return 0.40 * before + 0.60 * end


def posterior(scenarios, observed, first, options, draw, mode, width):
    """Kernel regression over analogous failures. Never consume a trial bank."""
    threshold = (draw.goal + first["model"]["back"] * 1000) / 5
    upper = (draw.edge - first["model"]["front"] * 1000) / 5
    xs = observed.x
    metrics = [view(tuple(v + shift for v in xs), threshold) for shift in (0, -1, 1)]
    if mode == "coarse":
        # Quantize once. Recomputing crossings at shifted origins would leak extra pixels.
        metrics = metrics[:1] * 3
    matches = []
    for row in scenarios:
        own = row["forecasts"][first["key"]]
        if own["edge"] is not None and own["edge"] <= draw.edge:
            continue
        # The virtual approach stops at the edge of the observable board.
        track = own["x"]
        stop = next((i for i, x in enumerate(track) if x >= upper), len(track) - 1)
        if stop < 9:
            continue
        expected = view(track[: stop + 1], threshold)
        distances = [distance(v, expected, mode) for v in metrics]
        matches.append((row["forecasts"], distances))
    if not matches:
        return {}, {}, 0, 0, None
    weights = []
    nearest = math.sqrt(min(v[0] for _, v in matches))
    for j in range(3):
        low = min(v[j] for _, v in matches)
        w = [math.exp(-0.5 * (v[j] - low) / (width * width)) for _, v in matches]
        total = sum(w)
        weights.append([v / total for v in w])
    n_eff = 1 / sum(p * p for p in weights[0])
    estimates, local = {}, {}
    # Include all ties at the fourth match. A distant, optimistic tail may not
    # authorize a new chassis without local support as well.
    neighborhoods = []
    for j in range(3):
        cutoff = sorted(r[j] for _, r in matches)[min(3, len(matches) - 1)]
        neighborhoods.append([i for i, (_, r) in enumerate(matches) if r[j] <= cutoff + 1e-9])
    for key in options:
        usable = [r[key]["edge"] is not None and r[key]["edge"] <= draw.edge for r, _ in matches]
        scores = [sum(w for w, passed in zip(col, usable, strict=True) if passed) for col in weights]
        estimates[key] = [round(s, 6) for s in scores]
        local[key] = min(
            sum(usable[i] for i in neighbors) / max(4, len(neighbors)) for neighbors in neighborhoods
        )
    return estimates, local, len(matches), round(n_eff, 3), round(nearest, 3)


def stopped(reason, **info):
    return {"action": "stop", "chosen": None, "why": reason, **info}


def decide(first_key, observation, menu, drawing, forecasts, fit, arm="motion"):
    require(arm in ARMS and first_key in menu and isinstance(observation, Observation), "unsupported repair")
    first = menu[first_key]
    options = sorted(set(menu) - {first_key})
    if not options:
        return stopped("No other checked program fits this inventory.")
    if not observation.x or observation.flags:
        return stopped(" ".join(observation.flags) or "No marker. Recover an uninterrupted side view.")
    x = observation.x
    if abs(x[0] * 5 + first["gap"] + 1000 * first["model"]["front"]) > 24:
        return stopped(
            "The GO position disagrees with the drawing by more than 24 mm. Check GO, direction, scale and marker position."
        )
    if len(x) < 10:
        return stopped("Too few frames. Recover the uncut view from GO.")
    summary = summarize(observation, drawing, first["model"])
    info = {"motion": summary}
    if len(x) < HORIZON and max(x) * 5 < summary["end_mm"] - 12 and summary["cue"] != "long":
        return stopped(
            "The clip ends before six seconds without a visible exit. Recover the missing end of the recording.",
            **info,
        )
    if summary["peak_mm"] < x[0] * 5 + 20:
        return stopped(
            "Motion below 20 mm cannot identify a timing fix. Inspect the drive train and marker with power isolated.",
            **info,
        )
    if arm in ("unguided", "direct"):
        group = sorted(
            (k for k in menu if menu[k]["hardware"] == first["hardware"]),
            key=lambda k: (duration(menu[k]), k),
        )
        if len(group) < 2:
            return stopped("No remaining motor-only edit.", **info)
        i = group.index(first_key)
        if arm == "unguided":
            chosen = group[(i + 1) % len(group)]
        else:
            delta = -1 if summary["cue"] == "long" else 1
            chosen = group[i + delta] if 0 <= i + delta < len(group) else group[i - delta]
        return {"action": "patch", "chosen": chosen, "why": "Fixed adjacent schedule comparison.", **info}
    width = fit["width"][arm]
    scores, local, n, effective, residual = posterior(
        forecasts, observation, first, options, drawing, arm, width
    )
    info.update(scores=scores, local=local, analogues=n, effective=effective, residual=residual)
    if not scores or (arm != "coarse" and residual > fit["distance_limit"]):
        return stopped(
            "No close motion match. Check scale and record the wheel and board together before committing parts.",
            **info,
        )
    best = max(min(v) for v in scores.values())
    viable = []
    for key, est in scores.items():
        change = edits(first, menu[key])
        cost = 1.0 if change[0] else 0.2
        # A replacement must survive the entire one-pixel origin perturbation.
        if change[0] and local[key] < fit["rebuild_floor"]:
            continue
        if min(est) <= cost / 5 or (not change[0] and min(est) < fit["patch_floor"]):
            continue
        viable.append((key, change, 5 * min(est) - cost))
    if not viable:
        drift = summary["rollback_mm"]
        cause = f"The marker rolled back {drift} mm. " if drift >= 15 else ""
        return stopped(
            cause + "No checked change clears the evidence threshold across a ±5 mm calibration shift. "
            "Keep this chassis. Check tyre slip and unloaded motor response separately.",
            best_floor=best,
            **info,
        )
    optimum = max(v for _, _, v in viable)
    near = [(key, c) for key, c, v in viable if v >= optimum - fit["tolerance"]]
    key, delta = min(near, key=lambda p: (p[1], -min(scores[p[0]]), p[0]))
    action = "rebuild" if delta[0] else "patch"
    why = (
        "The timing-only options lack comparable support. This is the smallest supported replacement in the checked menu."
        if action == "rebuild"
        else "Keep the original chassis. Apply the revised command timeline and verify the start reference."
    )
    return {"action": action, "chosen": key, "why": why, "eligible": [k for k, _ in near], **info}
