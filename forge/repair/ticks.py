"""Compile a frozen brake proposal to the exact timestamps the original runner can emit."""

from __future__ import annotations

from forge.io import require
from forge.repair.editor import stretch
from robobuilder.real import run_program


def compile_program(original, ms):
    requested = stretch(original, ms / 1000)
    actual = run_program(requested, 60)
    require(len(actual) == len(requested), "incomplete motor timeline")
    result, changes = [], []
    for i, (target, fired) in enumerate(zip(requested, actual, strict=True)):
        require(fired["i"] == i and abs(fired["t"] - target["t"]) < 0.010001, "not a single tick change")
        if target["t"] != fired["t"]:
            changes.append({"event": i, "requested_s": target["t"], "fired_s": fired["t"]})
        result.append({**target, "t": fired["t"]})
    require(
        result[-1]["t"] == ms / 1000 and result[0]["t"] == 0 and run_program(result, 60) == actual,
        "unreproducible timestamp or different brake",
    )
    return result, changes
