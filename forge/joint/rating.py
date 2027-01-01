"""Screen the most extended spring against its upper force, then search within that rating."""

from __future__ import annotations

from dataclasses import replace

from forge.io import require

from .challenge import Review
from .rescue import revise


def protect(s, review, pct, *, fits=None):
    require(
        type(pct) in (int, float) and 0 <= pct <= 50, "spring rate tolerance must be between 0 and 50 percent"
    )
    d = review.decision
    if d.chosen is None or not pct:
        return review
    rig = s.rig
    p = d.program(s.proposal)
    excess = []
    factor = 1.0 + pct * 0.01
    for eye in p.verify(rig):
        spec = eye["spring"]
        peak = factor * (spec["rated"] - eye["margins"]["force_margin_N"])
        if peak > spec["rated"] + 1.0e-9:
            excess.append({"code": spec["code"], "max_N": spec["rated"], "possible_N": peak})
    if not excess:
        return review
    limits = {k: replace(v, rated=v.rated / factor) for k, v in rig.stock.items()}
    restricted = replace(s, rig=replace(rig, stock=limits))
    reason = "Spring force could exceed the stock rating. Verify the maximum spring rate and unloaded length or supply a higher rated part."
    stop = replace(d, chosen=None, action="stop", refusal=reason, cost=(d.inquiry or {}).get("cost", 0.0))
    failure = Review(stop, review.models, review.tests, dict(review.report, overload=excess), None)
    # Candidate generation, including stock checks for both planes, uses
    # derated forces. The dynamics and reported parts keep their actual rates.
    return revise(restricted, failure, fits=fits) if rig.contact else failure
