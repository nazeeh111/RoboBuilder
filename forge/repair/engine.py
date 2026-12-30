"""Builder interface. Only a calibrated track, task, stock and approved menu enter the policy."""

from __future__ import annotations

import tempfile
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path

from forge.io import digest, read, require
from forge.repair import board, compact, field, menu, salvage, wheels
from forge.repair.bank import development
from forge.repair.chassis import HERE
from forge.repair.editor import edit
from forge.repair.geometry import Profile, choose
from forge.repair.kit import construct, review, scope, task
from forge.repair.policy import decide, stopped
from forge.repair.section import sections
from forge.repair.solids import dimensions, profile
from forge.repair.surfaces import Drawing
from forge.repair.video import Observation, summarize


def drawing(group, values):
    require(type(values) is dict, "provide the obstacle drawing")
    if group in ("compact", "field"):
        return board.parse(values)
    fields = {"surface", "landing_mm"}
    if group == "wheel":
        fields.add("dimension")
    require(set(values) == fields, "unexpected or missing drawing input")
    require(
        type(values["surface"]) is str
        and all(type(v) in (int, float) for k, v in values.items() if k != "surface"),
        "check the obstacle dimensions",
    )
    if group == "wheel":
        return Profile(**values)
    require(
        (values["surface"] == "ramp") == (group == "ridge"), "the first program does not support this drawing"
    )
    return Drawing(**values)


def describe(draw):
    return {
        **(board.elevation(draw) if isinstance(draw, board.Board) else asdict(draw)),
        "section_mm": [[list(a), list(b)] for a, b in draw.paths()],
        "ridges_mm": [list(p) for p in draw.ridges],
        "rear_goal_mm": draw.goal,
        "edge_mm": draw.edge,
    }


@lru_cache(maxsize=5)
def library(group):
    if group == "field":
        return field.catalogue(), sections(field=True)
    if group == "compact":
        return compact.catalogue(sources=True), sections(compact=True)
    if group == "wheel":
        return wheels.catalogue(), sections()
    pool = menu.catalogue(group)
    if group == "ridge":
        return pool, {"ramp": development(pool)}
    from checks.motion.forecasts import stored

    return pool, stored(pool)


@lru_cache(maxsize=20)
def shape_check(first):
    """Compare the forecast box with the component section at midspan. No judge access."""
    with tempfile.TemporaryDirectory() as tmp:
        _, p = construct(first, Path(tmp))
        m = library(scope(first))[0][first]["model"]
        stats = profile(dimensions(p), 1000 * m["height"])
        gap = round(1000 * m["clearance"], 3)
        return {**stats, "box_mm": gap, "excess_mm": round(stats["center_mm"] - gap, 3)}


def selection(first, obs, draw, mode, available, models, fit):
    """Pure action generation on the same input as the anonymous replay."""
    if isinstance(draw, board.Board):
        require(mode == "motion", "compact repairs use the wheel and timing menu")
        return salvage.repair(first, obs, draw, available, models)
    if isinstance(draw, Profile):
        require(mode == "motion", "no open motor editor for this wheel family")
        return choose(first, obs, draw, available, models)
    forecasts = models[draw.surface]
    if mode == "motion":
        return decide(first, obs, available, draw, forecasts, fit)
    require(mode == "retime", "choose motion or retime")
    response = edit(available[first], obs, draw, "retime")
    if "program" in response:
        response["motion"] = summarize(obs, draw, available[first]["model"])
        response["chosen"] = f"{first}@{response['end_ms']}"
        response["why"] = (
            "Fit a bounded brake time from this run. Keep all motors, levels, placements and the start gap."
        )
    else:
        response["chosen"] = None
    return response


def propose(first, obs, draw, mode="motion", inventory="upstream"):
    require(isinstance(obs, Observation), "video evidence required")
    group = scope(first)
    pool, models = library(group)
    require(
        first in pool and (group != "wheel" or "-small-" in first),
        "choose a qualified first program",
    )
    require(
        draw == drawing(group, board.elevation(draw) if group in ("compact", "field") else asdict(draw)),
        "unsupported task",
    )
    stock = task(inventory)["inventory"]
    available = menu.filter_parts(pool, stock)
    fit = read(HERE / "fit.json")
    context = {
        "first": first,
        "original_sha256": pool[first]["sha256"],
        "drawing": describe(draw),
        "mode": mode,
        "inventory": inventory,
        "eligible_programs": sorted(k for k, r in available.items() if r.get("approved", True)),
        "starting_reference_pass": pool[first].get("approved", True),
        "excluded_for_stock": {
            k: {pid: n - stock.get(pid, 0) for pid, n in v["bill"].items() if n > stock.get(pid, 0)}
            for k, v in pool.items()
            if k not in available
        },
        "evidence": {"x_5mm": list(obs.x), "flags": list(obs.flags), "hz": 8},
        "hardware_frame": pool[first]["chassis"],
        "source_gap_mm": pool[first]["gap"],
        "information": "Known design, stock, drawing and first horizontal motion only. No retry labels, trial identities or latent conditions.",
        "model_sha256": digest(models),
        "physical_pass": None,
        "target_pass": None,
    }
    if first not in available:
        return {
            **context,
            **stopped(
                "The starting robot is missing from this inventory. Include the installed pieces as well as spares."
            ),
        }
    if mode == "auto":
        # No custom-course result enters this choice. The original Ramp 1 results are
        # used for authorization only. Keep this composition separate from frozen arms.
        mode = "motion"
        if group in ("ridge", "new"):
            idea = selection(first, obs, draw, "retime", available, models, fit)
            if idea.get("chosen") and (review(idea["chosen"]) or {}).get("passed"):
                mode = "retime"
            else:
                context["timing_screen"] = (
                    idea.get("why")
                    if not idea["chosen"]
                    else "No exact reference pass for the proposed brake time."
                )
    context["policy"] = mode
    response = selection(first, obs, draw, mode, available, models, fit)
    if mode == "retime" and response["chosen"]:
        proof = review(response["chosen"])
        if not proof or not proof["passed"]:
            why = (
                "The proposed program has no exact three-trajectory qualification."
                if not proof
                else "The proposed program failed the original Ramp 1 reference check."
            )
            response = stopped(
                why + " Do not substitute the nearest time.",
                requested_ms=response["end_ms"],
                motion=response["motion"],
            )
    elif (
        group == "wheel"
        and response["chosen"] is None
        and response.get("blocked_under_power")
        and response.get("before", {}).get("gap_mm", 0) < -0.5
    ):
        if not any(k.startswith(first.split("-")[0] + "-large-") for k in pool):
            response["why"] = (
                "The small wheels may foul the obstacle. No large-wheel program passed all three original ramp checks for this frame. Inspect the motor-to-rail joints. Keep power disconnected."
            )
    if first in available and obs.x and not obs.flags:
        context["section"] = shape_check(first)
        section = context["section"]
        if section["excess_mm"] > 1:
            context["geometry_note"] = (
                f"The box assumes {section['box_mm']:g} mm of clearance across the body. At its centre, "
                f"the lowest modeled piece is {section['center_part']} at {section['center_mm']:g} mm. "
                "Before spending parts, measure the actual underside there and check a side view for a contact witness. "
                "A box-only snag is a reason to recheck the simulator. Horizontal motion alone cannot certify contact."
            )
        if mode == "motion" and group not in ("wheel", "compact", "field"):
            context["ablation"] = {
                arm: decide(first, obs, available, draw, models[draw.surface], fit, arm)["chosen"]
                for arm in ("coarse", "before", "after")
            }
    if response.get("chosen") in available:
        context["gap_mm"] = available[response["chosen"]]["gap"]
    else:
        context["gap_mm"] = pool[first]["gap"]
    return {**context, **response}
