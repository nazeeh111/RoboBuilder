"""Learn a residual on an upstream pass and decide what to do after a mismatch.

This is a predictive model. Another build failing on the same geometry is an
observable surrogate for a shared problem, never proof of a physical cause.
"""
from __future__ import annotations

from collections import defaultdict
import math

import numpy as np

from .evidence import SPLIT, dataset
from .io import STUDY, digest, read, require, sha
from .videos import load_signals

FEATURES = ("level", "log_pieces", "log_mass", "log_time", "motor_count", "fasteners_per_piece",
            "log_commands", "gear_density", "chain", "printed")
PENALTIES = (1., 4., 16., 64.)
ACTIONS = ("revise", "correct", "measure")
MEASUREMENTS = {
    "tip": "Film a level side view with the battery position, axle centres and first lift-off marked.",
    "off_path": "Measure lateral start error and yaw against a centreline and repeat from a jig.",
    "suspended": "Measure cord height, sag under load and roller centre height at the take-off edge.",
    "contact": "Measure unloaded and loaded clearance at the lip with a scale in the same plane.",
    "no_cross": "Record a stationary wide view with two distance marks and a visible driven wheel.",
}


def features(r):
    """Whitelist pre-build fields. Outcome, identity, model name and real images are not features."""
    return [float(r["level"]), math.log1p(r["pieces"]), math.log1p(r["mass_g"]),
            math.log1p(r["sim_s"]), float(r["motors"]), r["pins"]/r["pieces"],
            math.log1p(r["commands"]), r["gears"]/r["pieces"],
            float(bool(r["chains"])), float(r["printed"])]


def logistic(z):
    return 1/(1+np.exp(-np.clip(z, -30, 30)))


def regress(rows, penalty):
    x = np.array([features(r) for r in rows], dtype=float)
    y = np.array([r["crossed"] for r in rows], dtype=float)
    mu, sigma = x.mean(0), x.std(0)
    sigma[sigma < 1e-6] = 1
    z = np.column_stack([np.ones(len(x)), (x-mu)/sigma])
    reg = np.diag([.25] + [penalty]*x.shape[1])
    beta = np.zeros(z.shape[1])
    for _ in range(40):
        probability = logistic(z@beta)
        curvature = z.T @ ((probability*(1-probability))[:, None]*z) + reg
        step = np.linalg.solve(curvature, z.T @ (probability-y) + reg @ beta)
        beta -= step
        if abs(step).max() < 1e-9:
            break
    return {"mean": mu.tolist(), "std": sigma.tolist(), "weights": beta.tolist()}


def predict(model, row):
    v = (np.array(features(row)) - model["mean"]) / model["std"]
    return float(logistic(model["weights"][0] + np.dot(v, model["weights"][1:])))


def cue(signal):
    raw = signal["real"]
    if raw["flags"] or raw["motion_span"] is None:
        return "unclear"
    return "stationary" if raw["motion_span"] < .16 else "travel"


def task_key(row):
    return row["bench"], row["level"]


def diagnostic_counts(rows, observations):
    """One soft vote per configuration with a failure. No votes from singletons."""
    groups = defaultdict(list)
    for row in rows:
        groups[task_key(row)].append(row)
    by_cue = defaultdict(lambda: [0., 0.])
    for group in groups.values():
        negative = [x for x in group if not x["crossed"]]
        if len(group) < 2 or not negative:
            continue
        for anchor in negative:
            peers = [r for r in group if r["morphology"] != anchor["morphology"]]
            if not peers:
                continue
            for name in ("overall", cue(observations[anchor["id"]])):
                c = by_cue[name]
                c[0] += sum(not r["crossed"] for r in peers) / (len(peers)*len(negative))
                c[1] += sum(r["crossed"] for r in peers) / (len(peers)*len(negative))
    return dict(by_cue)


def fit(rows, observations):
    require(rows and len({r["id"] for r in rows}) == len(rows), "invalid training rows")
    require(all(r["split"] == "development" and r["bench"] in SPLIT["development"] and
                r["sim_pass"] is True for r in rows), "reserved or unsupported training observation")
    require(set(observations) == {r["id"] for r in rows}, "training video index mismatch")
    groups = sorted({r["bench"] for r in rows})
    require(len(groups) >= 3, "insufficient obstacle groups")
    losses, folds = {}, {}
    for penalty in PENALTIES:
        folds[penalty] = {}
        values = []
        for group in groups:
            train = [r for r in rows if r["bench"] != group]
            test = [r for r in rows if r["bench"] == group]
            m = regress(train, penalty)
            folds[penalty][group] = m
            values.append(float(np.mean([(predict(m, r)-r["crossed"])**2 for r in test])))
        losses[penalty] = values
    # Pick the strongest regularization within one group-level standard error of the best.
    best = min(PENALTIES, key=lambda k: float(np.mean(losses[k])))
    limit = np.mean(losses[best]) + np.std(losses[best], ddof=1)/math.sqrt(len(groups))
    selected = max(k for k in PENALTIES if np.mean(losses[k]) <= limit+1e-10)
    return {"fit": regress(rows, selected), "leave_group_out": folds[selected],
            "feature_order": list(FEATURES), "penalty": selected,
            "development_groups": groups, "fold_brier": {str(k): v for k, v in losses.items()},
            "prevalence": (1+sum(r["crossed"] for r in rows))/(2+len(rows)),
            "diagnostic_counts": diagnostic_counts(rows, observations),
            "ids": sorted(r["id"] for r in rows), "split_digest": digest(SPLIT)}


def train():
    rows, _ = dataset("development")
    result = fit(rows, load_signals("development", rows))
    result["inputs"] = {k: sha(STUDY / k) for k in
                        ("split.json", "development.json", "motion-development.json")}
    return result


def load_model():
    model = read(STUDY / "model.json")
    require(model["split_digest"] == digest(SPLIT), "split changed")
    for k, h in model["inputs"].items():
        require(sha(STUDY / k) == h, f"fit evidence drift in {k}")
    return model


def probability(model, row):
    require(row.get("sim_pass") is True, "no calibration for a simulated failure")
    require(model["feature_order"] == list(FEATURES), "model schema changed")
    p = predict(model["fit"], row)
    jack = [predict(m, row) for m in model["leave_group_out"].values()]
    return {"p": p, "leave_group_range": [min(jack), max(jack)]}


def acquisition(shared_risk, measurement_cost=.20, sensitivity=.85,
                revise_cost=1., correction_cost=1.):
    """Choose a Bayes action. The assay accuracy and costs are assumptions, not measurements.

    If the problem is shared, a blind hardware edit wastes a build. If isolated,
    a global correction loses a useful alternative. Measurement can change that
    choice. An unanswered measurement is not assigned a successful outcome.
    """
    q = shared_risk
    require(0 <= q <= 1 and 0 <= measurement_cost and .5 <= sensitivity <= 1 and
            0 < revise_cost and 0 < correction_cost, "invalid decision inputs")
    revise = q*revise_cost
    correct = (1-q)*correction_cost
    residual = (min(revise*sensitivity, correct*(1-sensitivity)) +
                min(revise*(1-sensitivity), correct*sensitivity))
    costs = {"revise": revise, "correct": correct, "measure": measurement_cost+residual}
    return {"action": min(costs, key=costs.get), "expected_loss": costs,
            "value_before_measurement_cost": min(revise, correct)-residual,
            "assumed_assay_accuracy": sensitivity, "measurement_cost": measurement_cost}


def diagnose(model, history, *, measurement_cost=.20, sensitivity=.85):
    """Only paid observations, same task, exact robot identities and paired video digests."""
    require(history and len({task_key(r) for r, _ in history}) == 1, "one configuration per sequence")
    require(len({r["morphology"] for r, _ in history}) == len(history), "a retake is not a new build")
    for row, signal in history:
        require(row["sim_pass"] and not row["crossed"], "diagnose only false simulated passes")
        require(signal["pair"] == digest([row["sim_sha256"], row["real_sha256"]]),
                "video does not belong to build")
    current, signal = history[-1]
    view = cue(signal)
    counts = model["diagnostic_counts"]
    a, b = counts.get(view, counts.get("overall", [0., 0.]))
    # Jeffreys smoothing; each additional independent failed sibling is a new vote.
    q = (a+.5+len(history)-1)/(a+b+len(history))
    advice = acquisition(q, measurement_cost, sensitivity)
    if view == "unclear":
        advice.update(action="measure", override="unreliable video")
    advice.update(shared_failure_proxy=q, motion=view, support_configurations=a+b,
                  observation_ids=[r["id"] for r, _ in history],
                  request=MEASUREMENTS.get(current["mode"], MEASUREMENTS["no_cross"]))
    return advice


def correction(prob, advice):
    """A local odds correction for the next alternative, with support shrinkage."""
    n = advice["support_configurations"]
    q = advice["shared_failure_proxy"]
    strength = n/(2+n)
    return float(logistic(math.log(prob/(1-prob)) - strength*math.log(q/(1-q))))


def revise_distance(previous, candidate, signal):
    """Frozen direct response. On stalling, prefer more drives per piece. Otherwise simplify."""
    motion = cue(signal)
    delta = abs(math.log((candidate["pieces"]+1)/(previous["pieces"]+1)))
    if motion == "stationary":
        return candidate["motors"] / (1+candidate["mass_g"]/250) + .10*delta
    return .10*delta - candidate["pieces"]/400 - .05*candidate["commands"]
