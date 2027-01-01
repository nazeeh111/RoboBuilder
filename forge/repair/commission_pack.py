"""Bundle a dry design or a measurement request for a measured family of possible ramps."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from checks.motion.commission_bank import validate
from checks.motion.commission_screen import ready
from checks.motion.preload_gate import AXLES, BASE, GATE, drawing, machine
from forge import viewer_export
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, encode, read, require, save, sha
from forge.package import courses, inventory, table
from forge.repair import preload_pack
from forge.repair.commission import PROGRAMS, decide, prepare, task_plan
from forge.repair.delta import apply, operations
from forge.repair.passage_pack import NOTICE, assembly, contents, export

PHRASES = {
    "keep": "Leave the original 3.05 s brake installed. No camera action.",
    "early": "Use the fixed 2.75 s brake in place of 3.05 s. No camera action.",
    "camera": "Install the 3.05 s brake and allow only a confirmed earlier time from the unmarked retry camera.",
}


def fixed(home, frame, t, request):
    stock, _ = prepare(request)
    _, path = machine(frame, t, home)
    info = inspect(path, stock)
    require(info["ok"] and not info["warnings"], "rejected fixed layout")
    parts = inventory(info, stock)
    steps = drawing(frame, path, info)
    access = info["insertion"] = screen(path, steps)
    require(len(access["placements"]) == 31, "missing insertion path")
    ref = read(GATE)[frame][str(t)]
    require(
        ref["judge"]["passed"]
        and sha(path) == ref["judge"]["sha256"]
        and set(ref["stops"]) == {"nominal", "offset", "late"}
        and all(v["held"] for v in ref["stops"].values()),
        "missing reference",
    )
    meta = {
        "frame": frame,
        "title": frame + " · " + format(t / 1000, ".2f") + " s",
        "dry_only": True,
        "design_sha256": sha(path),
        "state": "Unpowered inspection only",
        "task": "ramp_L1",
        "variant": frame,
        "physical_pass": None,
        "print_required": False,
        "stock_sha256": info["stock_digest"],
        "official_pass": True,
    }
    save(home / "assembly.json", steps)
    save(home / "paths.json", access)
    table(home / "inventory.csv", parts)
    save(home / "reference.json", ref)
    save(home / "program.json", info["schedule"])
    (home / "ASSEMBLY.md").write_text(assembly(frame, read(path), steps, access, info["schedule"]))
    (home / "TEST.md").write_text(
        "# Dry timing and fit review\n\nOnly the fixed timeline in program.json is selected. Keep power removed. "
        "Use viewer.html for the parts, installation paths and stock crossing check. "
        "Run python3 control.py --dry-run here to compare both receiver events. "
        "The parent DECISION.md describes the separate custom drawings. "
        "Before any authorized test check the actual loaded footprint, mounting, grip, "
        "delay and ability to disconnect power with an independent reviewer. "
        "Use an enclosed rig and catch. Record all starts, including failures. "
        "Measure full support and rest independently for at least five seconds. "
        "A stock crossing or simulation hold does not validate the physical robot.\n"
    )
    (home / "viewer.html").write_text(
        viewer_export.html(meta, path, parts, steps, info, ref["judge"], None, courses.task("ramp", 1), None)
    )
    shutil.copyfile(viewer_export.VIEWER / "fonts/OFL.txt", home / "OFL.txt")
    for f in NOTICE:
        shutil.copyfile(ROOT / f, home / f)
    shutil.copyfile(Path(__file__).with_name("fixed_player.py"), home / "control.py")
    save(home / "manifest.json", {**meta, "files": contents(home)})


def summary(plan):
    parts = plan["parts"]
    selected = plan["selected"]
    header = selected or ("Measure before choosing" if plan["action"] == "measure" else "Stop here")
    out = ["# " + header, "", "**Simulation only. Keep the battery disconnected.**", "", plan["why"], ""]
    if selected:
        frame, mode = selected.split("/")
        f, r = AXLES[frame]
        out += [
            PHRASES[mode],
            "",
            (
                "Use both L motors on receiver 1A, stacked. Level 6 at GO. Leave 1B idle. Start with a 25 mm gap. "
                f"Set axle centres at X = {f} and {r} mm. Keep the 352 mm level landing."
            ),
            "",
            (
                "Read kit/TEST.md. Open kit/viewer.html for the printable 3D guide. Check the 31 pieces in kit/inventory.csv. "
                "No print is required. Run python3 kit/control.py --dry-run. "
                "The viewer reports the stock course. This table reports the measured drawing options."
            ),
            "",
        ]
        if mode == "camera":
            out += [
                "Read kit/START.md for camera positions and the command for a fresh recording. The triggered time belongs to that recording alone.",
                "",
            ]
        if plan["installed"]:
            if frame == plan["installed"]:
                out += [
                    "Keep every installed piece in place. Check the source design and motor program. Inspect both joints, the gear mesh and free rotation. Stop for loose or damaged parts.",
                    "",
                ]
            else:
                out += ["An assembly change is needed. Read CHANGE.md before the new assembly steps.", ""]
    measurement = plan.get("measurement")
    if measurement:
        out += [
            "## Which reading resolves the choice?",
            "",
            "Measure from the same datum as the ramp drawing. Keep the error allowance. A reading outside every interval rules out the supplied options.",
            "",
            "| Nominal angle | Possible reading in mm |",
            "|---|---:|",
        ]
        for k, (lo, hi) in measurement["ranges_mm"].items():
            out.append(f"| {int(k) / 10:g}° | {lo:g} to {hi:g} |")
        out += [
            "",
            f"Repeat commission with --{measurement['axis']}-mm and the measured value. Use a new destination. No motor program has been issued.",
            "",
        ]
    out += ["## Available stock", ""]
    for n, q in parts.items():
        out.append(
            f"* {n} uses {q['parts']} pieces and {q['mass_g']:.2f} g in the model. "
            + ("Within limits." if q["fits"] else "Outside the parts, count or mass limit.")
        )
        for pid, count in sorted(q["missing"].items()):
            out.append(f"  * Missing {count} × {pid}.")
    if plan["checks"]:
        out += [
            "",
            "## Design checks",
            "",
            "| Drawing | Drive and policy | Holds | Extra margin | Worst final-second edge distance |",
            "|---|---|---:|---:|---:|",
        ]
        for angle, geom in plan["matches"].items():
            for k, panel in sorted(plan["checks"].items()):
                r = panel[angle]
                width = r["min_margin_mm"]
                display = f"{width:.1f} mm" if width is not None else "No complete window"
                out.append(
                    f"| {geom['nominal_deg']:g}° | {k} | {r['passes']} / 3 | {r['strict']} / 3 | {display} |"
                )
        out += [
            "",
            (
                "Keep means the installed 3.05 s timer, early means a fixed 2.75 s, and camera means a conditional advance. "
                "The last column uses complete measurement windows only. A failed or incomplete trial cannot qualify. "
                "Extra margin requires an entire tyre radius to each edge and height within 1.6 mm of the radius in the final second, in addition to a five-second hold."
            ),
            "",
            (
                f"Charged simulation checks · {plan['checks_needed']}. Every compatible drawing must pass all three checks. "
                "See decision.json for individual failures and the actual brake receipts. These checks use specified conditions. They do not estimate reliability."
            ),
            "",
        ]
        if not selected:
            reasons = {}
            for panel in plan["checks"].values():
                for r in panel.values():
                    for v in r["tests"]:
                        if not v["strict"]:
                            reasons[v["reason"]] = reasons.get(v["reason"], 0) + 1
            out += ["## Failed checks", "", *[f"* {k} · {n}" for k, n in sorted(reasons.items())], ""]
    return "\n".join(out) + "\n"


def exchange(home, plan):
    frame = plan["selected"].split("/")[0]
    prior = plan["installed"]
    with tempfile.TemporaryDirectory() as tmp:
        _, p = machine(prior, BASE, Path(tmp))
        before = read(p)
        path = home / "kit/design.json"
        after = read(path)
        from forge.io import digest

        patch = {
            "source_sha256": sha(p),
            "target_sha256": sha(path),
            "target_digest": digest(after),
            "operations": list(operations(before, after)),
        }
        require(apply(p, patch) == after, "incorrect change")
        shutil.copyfile(p, home / "before.json")
        save(home / "change.json", patch)
    if frame == prior:
        return
    old, new = AXLES[prior], AXLES[frame]
    lines = [
        "# Reposition the two drives",
        "",
        "Dry fit only. Reuse all 31 pieces. No part substitutions or prints.",
        "",
        "1. Remove power. Unplug the motors and lift the receiver and battery. Mark the front and rear pinion pairs.",
        "2. Support the frame. Pull wheels off along both shafts. Retain the gears. Remove the long axles, then the pinions and short shafts. Release both beams without forcing a pin.",
        "3. Move each motor, both shafts, pins, gear pair and wheels together by the amount below. The two 3703 beams and central deck keep their original centres.",
        "",
    ]
    for i, label in enumerate(("Front", "Rear")):
        lines.append(
            f"* {label} axle · X = {old[i]} to {new[i]} mm. Shift the whole module by {new[i] - old[i]:+d} mm."
        )
    lines += [
        "",
        "4. Follow kit/ASSEMBLY.md from the motor placement. Recheck hole numbers before seating either axle. Confirm both gears turn freely, all pins and studs are seated and wires do not foul the wheels.",
        "5. Review both events in kit/program.json. Never transfer a camera reading from the original frame. No physical result is implied.",
        "",
    ]
    (home / "CHANGE.md").write_text("\n".join(lines))


def populate(home, request, pre, records, evidence):
    home.mkdir()
    save(home / "task.json", request)
    plan = decide(request, pre, records)
    save(home / "decision.json", plan)
    (home / "DECISION.md").write_text(summary(plan))
    save(
        home / "source.json",
        {
            "installed_sha256": pre["parts"][pre["installed"]]["source_sha256"] if pre["installed"] else None,
            "evidence": "fresh" if evidence else "stored" if records else "none",
        },
    )
    if evidence:
        save(home / "simulation.json", evidence)
    for f in NOTICE:
        shutil.copyfile(ROOT / f, home / f)
    if plan["selected"]:
        frame, mode = plan["selected"].split("/")
        if mode == "camera":
            preload_pack.populate(home / "kit", frame, request["inventory"])
        else:
            fixed(home / "kit", frame, PROGRAMS[mode], request)
        if plan["installed"]:
            exchange(home, plan)
    save(home / "manifest.json", {"dry_only": True, "physical_pass": None, "files": contents(home)})
    return plan


def build(request, dest, *, before=None, archive=None, simulate=False):
    require(not dest.exists() and not dest.is_symlink(), "choose a new destination")
    if archive:
        require(
            not archive.exists()
            and not archive.is_symlink()
            and not archive.resolve().is_relative_to(dest.resolve()),
            "choose a fresh ZIP outside the output",
        )
    pre = task_plan(request, sha(before) if before else None)
    if simulate and not pre.get("action"):
        import importlib.util

        require(
            importlib.util.find_spec("mujoco") is not None,
            "install the full Linux simulation environment for a new drawing",
        )
    cards, evidence = ready(request, pre, sim=simulate)
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "plan"
        plan = populate(p, request, pre, cards, evidence)
        shutil.copytree(p, dest)
    require(contents(dest) == read(dest / "manifest.json")["files"], "changed files during copy")
    if archive:
        export(dest, archive)
    return plan


def audit(home):
    require(
        home.is_dir() and not home.is_symlink() and all(not f.is_symlink() for f in home.rglob("*")),
        "unexpected link",
    )
    manifest = read(home / "manifest.json")
    require(manifest == {"dry_only": True, "physical_pass": None, "files": contents(home)}, "changed plan")
    request = read(home / "task.json")
    origin = read(home / "source.json")
    pre = task_plan(request, origin["installed_sha256"])
    evidence = {}
    if origin["evidence"] == "fresh":
        require("action" not in pre, "wrong evidence type")
        evidence = read(home / "simulation.json")
        require(set(evidence) == set(pre["matches"]), "missing course")
        frames = tuple(n for n, r in pre["parts"].items() if r["fits"])
        cards = {k: validate(int(k), frames, False, v["data"], v["traces"]) for k, v in evidence.items()}
    else:
        cards, _ = ready(request, pre)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "repeat"
        plan = populate(root, request, pre, cards, evidence)
        require(
            encode(read(root / "manifest.json")) == encode(manifest), "changed scope, selection or package"
        )
    return plan


def cli(a):
    if a.command == "commission":
        request = read(a.task)
        if a.inventory:
            stock = read(a.inventory)
            request["inventory"] = stock.get("inventory", stock) if isinstance(stock, dict) else stock
        for name in ("rise", "crest"):
            v = getattr(a, name + "_mm")
            if v is not None:
                request["drawing"][name + "_mm"] = v
        plan = build(request, a.out, before=a.design, archive=a.zip, simulate=a.simulate)
        folder = a.out
    else:
        plan = audit(a.folder)
        folder = a.folder
    print("DRY ONLY", plan["action"].upper(), plan["selected"] or "No program")
    print(plan["why"])
    if plan["measurement"]:
        for key, pair in plan["measurement"]["ranges_mm"].items():
            print(f"{int(key) / 10:g}° · {pair[0]:g} to {pair[1]:g} mm")
    for name, r in plan["parts"].items():
        if r["missing"]:
            print(name, "missing", r["missing"])
    print(folder / "DECISION.md")
    if plan["selected"]:
        print(folder / "kit/viewer.html")
