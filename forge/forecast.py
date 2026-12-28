"""Keep the reference simulator immutable. Export a trial-specific predictive alternative."""

from __future__ import annotations

from .active import chassis, grid, posterior, updated
from .io import ROOT, STUDY, digest, read, require, sha
from .rescue import forecast, weigh


def propose(ledger, first, observation, allowed, *, guard, reading=None, agreement=False):
    bank = ledger["prior"]
    require(ledger["source_sha256"] == sha(ROOT / "native/terrain.cpp"), "solver drift")
    require(observation["design_sha256"] == ledger["controls"][first], "first design mismatch")
    require(observation["result"] == "fail", "a false pass is required")
    if agreement:
        from .agreement import Policy

        policy = Policy()
        options = sorted(set(allowed) | {first})
        combined = policy.decide(options, first, observation)
        selected = combined
        if reading:
            kind, signal = reading
            require(kind == combined["request"] and signal in combined["after"], "unexpected diagnostic")
            selected = combined["after"][signal]
        parameters = None
        weights = None
        rows = {}
        for key, p in selected["success"].items():
            old = {
                engine: sum(v[key]["passed"] for v in bank.values()) / len(bank)
                for engine, bank in policy.banks.items()
            }
            rows[key] = {
                "design_sha256": ledger["controls"][key],
                "different_hardware": chassis(key) != chassis(first),
                "official_pass": True,
                "prior": min(old.values()),
                "prior_by_engine": old,
                "posterior": p,
                "posterior_by_engine": {engine: v[key] for engine, v in selected["by_engine"].items()},
            }
    else:
        weights = forecast(first, observation, bank) if guard else posterior(bank, observation, first)
        require(weights, "no supported settings")
        prior = grid()[0]
        if reading:
            key, signal = reading
            if guard:
                _, weights = weigh(first, weights, bank, key, signal, prior)
            else:
                require(key == "speed", "active controller measures speed")
                _, weights = updated(weights, bank, first, signal)
        parameters = {}
        for field in ("power", "grip", "delay", "drag"):
            parameters[field] = {
                "prior_mean": sum(getattr(v[0], field) for v in prior.values()) / len(prior),
                "posterior_mean": sum(w * getattr(prior[i][0], field) for i, w in weights.items()),
            }
        rows = {}
        for key in sorted(allowed):
            if key == first:
                continue
            rows[key] = {
                "design_sha256": ledger["controls"][key],
                "different_hardware": chassis(key) != chassis(first),
                "official_pass": True,
                "prior": sum(r[key]["passed"] for r in bank.values()) / len(bank),
                "posterior": sum(w * bank[i][key]["passed"] for i, w in weights.items()),
            }
    model = {
        "schema": 1,
        "bank_sha256": digest(ledger),
        "method": "agreement" if agreement else "guard" if guard else "active",
        "training_case": {
            k: observation[k]
            for k in ("design_sha256", "course_sha256", "trial_id", "clip_sha256", "camera", "approach_frame")
        },
        "first": first,
        "reading": reading,
        "physics_weights": weights,
        "assumed_parameter_means": parameters,
        "predictions": rows,
        "status": "experimental, never promoted automatically",
    }
    if agreement:
        model.update(agreement_fit_sha256=digest(policy.fit), aggregation="smaller of the two forecasts")
    if observation.get("synthetic"):
        model.update(synthetic=True, status="virtual lab only, ineligible for physical scoring")
    return {"fingerprint": digest(model), "model": model}


def score(frozen, fingerprint, trial, variant):
    """Require a prior fingerprint and recompute the predictions from its recorded inputs."""
    model = frozen["model"]
    require(fingerprint == frozen["fingerprint"] == digest(model), "forecast fingerprint changed")
    require(model["schema"] == 1, "unsupported forecast schema")
    require(not model.get("synthetic"), "synthetic lab forecasts cannot score field trials")
    require(
        trial["result"] in ("pass", "fail")
        and trial["new_capture"] is True
        and trial["operator_reviewed"] is True,
        "need independent adjudicated video",
    )
    train = model["training_case"]
    require(trial["course_sha256"] == train["course_sha256"], "course changes are out of scope")
    for field in ("design_sha256", "clip_sha256", "trial_id"):
        require(trial[field] != train[field], f"reused {field}")
    ledger = read(STUDY / "decision-bank.json")
    require(model["bank_sha256"] == digest(ledger), "bank changed")
    require(
        variant in model["predictions"] and chassis(variant) != chassis(model["first"]),
        "distinct hardware required for correction validation",
    )
    row = model["predictions"][variant]
    require(
        trial["design_sha256"] == row["design_sha256"] == ledger["controls"][variant],
        "no prediction for this exact build",
    )
    rebuilt = propose(
        ledger,
        model["first"],
        {**train, "result": "fail"},
        model["predictions"],
        guard=model["method"] == "guard",
        agreement=model["method"] == "agreement",
        reading=model["reading"],
    )
    require(rebuilt["fingerprint"] == fingerprint, "forecast could not be reproduced")
    y = int(trial["result"] == "pass")
    scores = {
        "unchanged": (1 - y) ** 2,
        "uncorrected_ensemble": (row["prior"] - y) ** 2,
        "corrected_ensemble": (row["posterior"] - y) ** 2,
    }
    return {
        "trial_id": trial["trial_id"],
        "variant": variant,
        "observed": trial["result"],
        "forecast": fingerprint,
        "clip_sha256": trial["clip_sha256"],
        "brier": scores,
        "change": scores["corrected_ensemble"] - scores["uncorrected_ensemble"],
        "status": "one out-of-build observation only, no parameter promotion",
    }
