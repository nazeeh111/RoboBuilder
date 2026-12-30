"""Hash-bound dry-run repair kits. Only an exact three-trajectory reference pass can ship."""

from __future__ import annotations

import tempfile
from pathlib import Path

from forge.assembly import sequence
from forge.design import check_input, inspect
from forge.io import ROOT, digest, read, require, save, sha
from forge.judge import check_binding
from forge.repair import compact, field, menu, wheels
from forge.repair.chassis import FRAMES, HERE
from forge.repair.ticks import compile_program


def task(inventory="upstream"):
    return check_input({**read(ROOT / "examples/task.json"), "inventory": inventory})


def scope(key):
    prefix = key.split("-")[0]
    if prefix in field.FRAMES:
        return "field"
    if prefix in compact.FRAMES:
        return "compact"
    if prefix in wheels.AXLES:
        return "wheel"
    if prefix in FRAMES:
        return "new"
    require(prefix == "pair", "unknown starting frame")
    return "ridge"


def parse_edit(token):
    source, mark, value = token.partition("@")
    if not mark:
        return source, None
    require(
        value.isascii()
        and value.isdigit()
        and 3 <= len(value) <= 5
        and value[0] != "0"
        and int(value) % 50 == 0,
        "invalid brake time",
    )
    return source, int(value)


def construct(token, folder):
    key, ms = parse_edit(token)
    if scope(key) == "field":
        require(ms is None, "unqualified field timeline")
        return field.draft(key, folder)
    if scope(key) == "compact":
        require(ms is None, "unqualified compact timeline")
        return compact.draft(key, folder)
    if scope(key) == "wheel":
        require(ms is None, "unqualified wheel timeline")
        return wheels.draft(key, folder)
    build, path = menu.design(key, folder)
    if ms is not None:
        data = read(path)
        data["motor_program"], _ = compile_program(data["motor_program"], ms)
        save(path, data)
    return build, path


def review(token):
    """Only the unmodified reference simulation is available to the compiler."""
    key, ms = parse_edit(token)
    require(ms is not None and scope(key) in ("ridge", "new"), "unknown time edit")
    frame = key.split("-")[0] if scope(key) == "new" else "ridge"
    file = HERE / (frame + "-edits.json")
    if not file.is_file():
        return None
    block = read(file)
    result = block["verdicts"].get(token)
    if result is None:
        return None
    return {
        **result,
        "verification": {
            "origin": "recorded",
            "case": token,
            "run": block["run"],
            "revision": block["revision"],
        },
    }


def lookup(token, path):
    key, ms = parse_edit(token)
    if ms is not None:
        result = review(token)
        require(result is not None, "no exact reference qualification for this timeline")
        require(
            result["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"),
            "judging parameters changed",
        )
    elif scope(key) == "field":
        result = field.reference(key, path)
    elif scope(key) == "compact":
        result = compact.reference(key, path)
    elif scope(key) == "wheel":
        result = wheels.reference(key, path)
    else:
        result = menu.reference(key, path)
    require(result["verification"]["origin"] == "recorded", "unrecorded program")
    check_binding(result, path, "ramp", 1)
    require(result["passed"], "reference qualification failed")
    return result


def trial_plan(meta, report):
    from forge.repair.guard import stopping

    binding = meta["repair"]
    status = stopping(meta["variant"], meta["design_sha256"])
    d = binding["drawing"]
    b = binding["gap_mm"]
    return f"""# Dry verification of {meta["variant"]}

**{status["message"]}**

This kit cannot operate hardware. The original three-trajectory check and
the five viewer projections apply to stock Ramp 1 only. The separate target
is **{d["surface"]}** with a {d["landing_mm"]:.2f} mm nominal landing.
All values in repair.json use millimetres. Use its section lines and
ridge radii to compare the requested obstacle against a measured drawing.
For the older short-deck demonstration the controller was given a common
nominal drawing. The hidden board length must be measured separately.

1. Confirm the source file digest `{binding["source_sha256"]}`. Set aside the
   specified returns. Check actual counts and dry fit with power isolated.
   Sight both axles, tooth mesh, shaft retention, cable slack and full wheel
   rotation. Stop at binding, loose joints or unexplained clearance.
2. In this directory run `python3 control.py --dry-run`. Match the printed
   commands to program.json. Check both motors, polarity, start gap
   **{b:g} mm** from the leading edge, and terminal brake.
3. A future controlled study requires separate bench approval, an operator,
   a catch barrier and disconnect, verified bridge timing and measured grip,
   mass, battery state and geometry. Pre-register paired repeats of the old
   and proposed programs, preserve starts and randomize order within blocks.
   Log each run in trials.csv including failures, interventions and video hashes.
4. Film a fixed perpendicular view from before GO through the whole five-second
   hold. Calibrate the horizontal axis at the marker plane. The red marker is
   at the projected centre of mass. Also keep the tyres, rear edge and landing
   boundaries visible. Trial success requires the rear to clear the landing
   start by 10 mm, full support within both edges and an upright five-second
   hold without assistance. A six-second marker trace alone cannot prove this.

The target crossing, actual assembly fit, braking and improvement are all
unverified on hardware. Record a model disagreement independently of any
change to the robot. Do not count a new simulation as a physical rescue.
"""


def verify_target(folder, manifest, checks):
    path = folder / "design.json"
    require(
        manifest.get("dry_only") is True and "repair.json" in manifest["files"], "repair kit must stay dry"
    )
    link = read(folder / "repair.json")
    require(
        link == manifest.get("repair") and link["target"] == manifest["variant"], "repair metadata mismatch"
    )
    with tempfile.TemporaryDirectory() as tmp:
        build, expected = construct(link["target"], Path(tmp) / "target")
        _, source = construct(link["source"], Path(tmp) / "source")
        require(
            sha(source) == link["source_sha256"]
            and sha(expected) == sha(path)
            and build.key == manifest["spec"],
            "unexpected hardware or motor program",
        )
    require(checks["judge"] == lookup(link["target"], path), "wrong reference record")
    require(sha(folder / "control.py") == sha(ROOT / "forge/control.py"), "repair player changed")
    import csv
    from io import StringIO

    from forge.package import guide, inventory

    stock = task(link["inventory"])
    report = inspect(path, stock)
    require(
        report["ok"] and not report["warnings"] and report["stock_digest"] == manifest["stock_sha256"],
        "stock or fit discrepancy",
    )
    require(
        all(digest(v) == digest(checks["mechanical"][k]) for k, v in report.items()),
        "mechanical results changed",
    )
    rows = inventory(report, stock)
    actual = list(csv.DictReader(StringIO((folder / "inventory.csv").read_text())))
    require(actual == [{k: str(v) for k, v in r.items()} for r in rows], "changed inventory")
    steps = sequence(read(path), build.family, report)
    require(
        steps == read(folder / "assembly.json")
        and guide(manifest, read(path), steps, checks["mechanical"]) == (folder / "ASSEMBLY.md").read_text(),
        "changed assembly guide",
    )
    require((folder / "TEST.md").read_text() == trial_plan(manifest, report), "changed test plan")
