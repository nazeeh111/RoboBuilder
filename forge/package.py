"""Materialize a complete, standalone build folder without writing a device."""

from __future__ import annotations

import csv
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from robobuilder import courses
from robobuilder.core.design import Design, ir_mapping

from .assembly import sequence
from .design import Build, check_input, draft, inspect
from .io import ROOT, STUDY, digest, read, require, save, sha
from .judge import check_binding, official
from .physics import record, simulate, terrain
from .search import projected, propose, screen, verify_convergence

CATALOG = ROOT / "robobuilder/core/data/inventory.json"
PLANS = {
    "ridge96": "pair-96-8x24-d0",
    "ridge96-prior": "pair-96-8x24-d4",
    "ridge112": "pair-112-8x24-p2",
    "original": "pair-96-8x24-p0",
    "star8": "star8",
    "rope": "rope-retest",
}


def named_spec(key, folder):
    Path(folder).mkdir(parents=True, exist_ok=True)
    if key == PLANS["rope"]:
        from .rope import DESIGN, verified_source

        verified_source()
        path = Path(folder) / "design.json"
        shutil.copyfile(DESIGN, path)
        return Build("rope", 112, "24:40"), path
    if key == "star8":
        from .printable import DESIGN, register

        register()
        path = Path(folder) / "design.json"
        shutil.copyfile(DESIGN, path)
        return Build("star", 240, "15:1"), path
    family, span, gears, phase = key.split("-")
    build = Build(family, int(span), gears.replace("x", ":"))
    if phase.startswith("d"):
        v = read(STUDY / "diversity.json")[int(phase[1:])]
        require(v["width"] == int(span) and v["gear"] == build.gears, "program and build disagree")
        prog = [{"t": t, "level": l, "motor": "all"} for t, l in v["events"]]
        path = draft(build, prog, 25, Path(folder) / "design.json")
    elif key == PLANS["original"]:
        path = Path(folder) / "design.json"
        shutil.copyfile(ROOT / "examples/pair.json", path)
    else:
        task = {"bench": "ramp", "level": 1}
        prog, gap = propose(build, build.compile(), task, int(phase[1:]))
        path = draft(build, prog, gap, Path(folder) / "design.json")
    return build, path


def exact_verdict(path, task, *, rerun=False):
    """Cache is keyed by entire file and course. Do not approve a neighboring program."""
    bench, level = task["bench"], task["level"]
    if not rerun:
        for filename in ("baseline", "shortlist", "diversity-verdicts", "printed-verdict", "trials/retake"):
            frozen = read(STUDY / f"{filename}.json")
            verdicts = frozen["verdicts"] if "verdicts" in frozen else {"rope-retest": frozen["verdict"]}
            for name, v in verdicts.items():
                if v["course"] != f"{bench}_L{level}" or v["sha256"] != sha(path):
                    continue
                check_binding(v, path, bench, level)
                if "params_sha256" in v:
                    require(
                        v["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"),
                        "the recorded physical parameters have changed",
                    )
                return {
                    **v,
                    "verification": {
                        "origin": "recorded",
                        "case": name,
                        "run": frozen["run"],
                        "revision": frozen.get("revision", frozen.get("sha")),
                    },
                }
    result = official(path, bench, level)
    return {**result, "verification": {"origin": "live simulation"}}


def table(path, rows):
    with Path(path).open("w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def inventory(report, task):
    parts = read(CATALOG)["parts"]
    if any(pid.startswith("p3d_") for pid in report["bom"]):
        from .printable import SPEC, WHEEL

        parts[WHEEL] = {"name": "Print allowance · eight-spoke wheel", "unit_mass_g": read(SPEC)["mass_g"]}
        task = {**task, "inventory": {**task["inventory"], WHEEL: 4}}
    return [
        {
            "id": pid,
            "item": parts[pid]["name"],
            "used": n,
            "available": task["inventory"][pid],
            "left": task["inventory"][pid] - n,
            "unit_g": parts[pid]["unit_mass_g"],
        }
        for pid, n in report["bom"].items()
    ]


def wire_text(schedule):
    lines = []
    for m in schedule["motors"]:
        stacked = f", stacked with {m['stacked_on']}" if m.get("stacked_on") else ""
        color = "red" if m["output"] == "A" else "blue"
        lines.append(
            f"{m['label']} ({m['motor']}) goes to channel {m['channel']}, "
            f"output {m['output']} ({color}){stacked}."
        )
    return lines


def guide(meta, d, steps, report):
    schedule = report["schedule"]
    xyz = {p["name"]: p for p in d["parts"]}
    picking = (
        "Pick 57 stock pieces and print four matching wheels. See print/PRINT.md. "
        "Resolve the retention and lead warnings before considering a powered trial."
        if meta["print_required"]
        else f"Pick {sum(report['bom'].values())} pieces from inventory.csv. No printing is required for the robot."
    )
    out = [
        f"# {meta['title']} · {meta['task']}",
        "",
        f"**{meta['state']}**  ",
        f"Design SHA-256 `{meta['design_sha256']}`",
        "",
        "Use viewer.html offline to rotate the actual parts, isolate a step or inspect wiring.",
        picking,
        "This check uses the supplied counts. Confirm the physical stock, electrical condition and fit separately.",
        "",
        "## Orientation and preparation",
        "",
        "X points forward, Y points left and Z points up. Dimensions are in millimetres. "
        "Coordinates refer to model origins. A stud pitch is 8 mm. The right side is negative Y. "
        "Keep the pack unpowered throughout assembly. Work on a flat jig. Do not force a fit.",
        "",
        "The inventory covers robot parts only. Also supply the cells for the box, a compatible "
        "IR bridge and emitter, a USB host, the measured course, a catch barrier and a camera. "
        "Inspect the actual battery box and use the cells specified for it.",
        "",
    ]
    if "repair" in meta:
        out += [
            "**Dry fit only.** Follow CHANGE.md in the parent directory for the exchange order. "
            "The reference course and forecasts in this kit describe Ramp 1. "
            "The actual target drawing is in repair.json. Do not transfer reference results to it.",
            "",
        ]
    if "landing" in meta:
        out += [
            "## Stopping check",
            "",
            meta["landing"]["note"],
            "",
            "See landing.json for the time series and five-second wheel-centre test.",
            "",
        ]
    if "insertion" in report:
        out += [
            "## Insertion paths",
            "",
            report["insertion"]["scope"],
            "",
            "Use the part selector under the model. Drag towards Seated to follow the checked path. "
            "Positions in the table are final. Approach from the indicated side of the robot.",
            "",
        ]
    if meta["variant"] == PLANS["rope"]:
        out += [
            "## Historical reference",
            "",
            "The authors recorded three crossings with this design. This reproduction is dry only. "
            "Two 33-link loops account for 66 of the 176 pieces. The direction flag on the M motor "
            "is already mapped to negative IR. Never energize this unmodified reference.",
            "",
            "Read historical.json for the original and redesigned trial IDs and the simulated crossing times. "
            "The receiver uses battL. Keep battR disconnected.",
            "",
        ]
    if report["warnings"]:
        out += ["## Review these fit warnings first", ""] + ["- " + w for w in report["warnings"]] + [""]
    for s in steps:
        out += [
            f"## {s['number']}. {s['title']}",
            "",
            s["action"],
            "",
            "| Instance | ID | X | Y | Z | Yaw | Spin |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
        for name in s["parts"]:
            p = xyz[name]
            out += [
                "| "
                + " | ".join(
                    [
                        name,
                        p["part"],
                        *[f"{x:g}" for x in p["pos_mm"]],
                        f"{p.get('yaw_deg', 0):g}°",
                        f"{p.get('spin_deg', 0):g}°",
                    ]
                )
                + " |"
            ]
        if "insertion" in report:
            sources = [r for r in report["insertion"]["placements"] if r["step"] == s["number"]]
            out += ["", "Bring the parts in one at a time in this order.", ""]
            out += ["- " + r["part"] + " from " + r["from"] for r in sources]
        if s["joins"]:
            out += ["", "Connections at this step", ""]
            for j in s["joins"]:
                spec = f", {j['studs']} studs" if "studs" in j else ""
                out += [f"- {j['child']} to {j['parent']} ({j['kind']}{spec})"]
        out += ["", "**Check**  ", s["check"], ""]
    if meta["spec"].startswith("designs/"):
        out += [
            "## Assembly review",
            "",
            "This library-derived sequence follows the joint graph. "
            "Resolve the insertion order and physical access on a bench before powering the robot. "
            "The motors are disabled in this package.",
            "",
        ]
    if d.get("chains") or d.get("gear_meshes"):
        out += ["## Transmission", ""]
        for g in d.get("gear_meshes", []):
            out += [f"- Mesh {g['gear_a']} with {g['gear_b']} and verify clearance by hand."]
        for c in d.get("chains", []):
            out += [
                f"- Close {c['links']} links of 3711 around the sprockets in this order — "
                + " → ".join(c["gears"])
                + ". The viewer shows schematic routing at the pitch line. Check tension and tooth engagement by hand."
            ]
        out += [""]
    out += [
        "## Wiring and program",
        "",
        *["- " + s for s in wire_text(schedule)],
        "",
        "Use the receiver’s channel selector. Keep the sensor in sight of the emitter. "
        "Output signs include shaft orientation. Do not invert them a second time.",
        "",
        "| Time from GO | Channel | A | B |",
        "|---:|---:|---:|---:|",
    ]
    for event in schedule["ir"]:
        out += [f"| {event['t']:.2f} s | {event['ch']} | {event['A']} | {event['B']} |"]
    out += [
        "",
        "From this folder run `python3 control.py --dry-run`. It prints the bridge commands "
        "without opening a serial device. The included bridge source requires IRremote 4.x. "
        "A live operator also needs pyserial. Read TEST.md before any live operation.",
        "",
        "The player refreshes combination messages every 0.30 s where timing allows. It requests "
        "braking for five seconds after the last event and then floats both outputs. Braking is "
        "not a physical parking lock. Bridge acknowledgement confirms transmission only.",
        "",
        "## Attribution",
        "",
        "Derived from RoboBuilder by Ghadi Nehme, Dahyun Nam, Akshay Govind "
        "Srinivasan and Faez Ahmed. See NOTICE.md and the included license texts.",
        "",
    ]
    return "\n".join(out)


def test_plan(meta, course, report):
    if "repair" in meta:
        from .repair.kit import trial_plan

        return trial_plan(meta, report)
    gap = report["schedule"].get("start_gap_mm")
    if gap is None:
        gap = -(course["start"]["front_x"] or 0) * 1000
    dimensions = course["description"]
    extra = ""
    if meta["print_required"]:
        extra = (
            "**Hold powered work.** Resolve every retention and wiring finding in ASSEMBLY.md. "
            "Check the print fit and assembly by hand. Only the dry player is enabled for this version. "
            "Use the separate course-parts guide. Record any change as a new design requiring simulation."
        )
    if meta["variant"] == PLANS["rope"]:
        return f"""# Rope retest inspection plan

**Dry inspection only. Leave power disconnected.** This package reproduces the
authors' design, including its known warnings. Their filmed prototypes do
not certify the assembly in front of you. See historical.json for identities.

## Check the course

{dimensions}. Use the included course-parts files and COURSE.md. Verify
cord diameter, unloaded sag, anchor alignment, edge height and the deck
gap. Record loaded deflection separately. Use a supporting tray under
the complete span. Keep the robot supported while checking groove fit.
Do not balance an unsecured assembly over a drop.

## Check the machine

1. Check all 110 rigid placements and two 33-link loops. Inspect the
   actual fastener engagement against the warnings in ASSEMBLY.md.
2. Check the 24-to-40 motor drive, both grooves, four idler meshes and
   both chain paths through full revolutions by hand. Inspect the shaft
   for loss of engagement and the outboard box supports for peel.
3. Run only the dry player. The source requests braking at 16 seconds,
   well after the simulated crossing at 5.099 seconds. Crossing is not
   a contained stop. The player in this kit disables live execution.
4. A future operator would need an approved, enclosed rig, independent
   retention and power isolation, an inspected drive and battery mount,
   a verified stop margin and a reviewed procedure before powered trials.
   Any change requires a new design hash, simulation and fresh evidence.
   Record each stop, fall, early intervention or failed transmission.
"""
    if course["bench"] == "ramp":
        p = course["params"]
        top = next(s for s in course["shapes"] if s["name"] == "plateau")
        limit = 1000 * (top["pos"][0] + top["size"][0] / 2)
        extra = (
            f"Set the {p['panel_mm'][0]:g} × {p['panel_mm'][1]:g} × {p['panel_mm'][2]:g} mm "
            f"board at {p['slope_deg']}°. The top deck starts at X = {p['plateau_x_m'] * 1000:.2f} mm, "
            f"ends at X = {limit:.2f} mm and sits {p['rise_m'] * 1000:.1f} mm above the approach. "
            "Tape the upper hinge, support the lower lip and verify the crest gap against course.json. "
            "Do not lengthen the scored landing. Provide a separate containment area beyond it."
        )
    if "landing" in meta:
        extra += "\n\n" + meta["landing"]["note"]
        if meta["landing"]["selected"]:
            extra += (
                "\n\nIn 16 separate operating settings the selected program kept its wheel centres "
                "on the simulated platform every time. One setting missed a stricter 3 mm tyre "
                "clearance test. The estimated front tyre margin there was −21.33 mm. "
                "A physical stopping margin has yet to be measured."
            )
        extra += (
            "\n\nMeasure clearance to the actual tyre and body envelope, not just the wheel centres. "
            "Leave room for latency, wheel slip, board error and handling tolerances. "
            "Hold powered tests if a positive physical margin cannot be demonstrated separately."
        )
    return f"""# {meta["title"]} controlled trial plan

No physical trial is recorded for this package. The planned course is {meta["task"]}.
An authorized operator must review the actual equipment and venue before energizing it.

## Set up and contain

{dimensions}.

{extra}

Use a {course["start"]["approach_board_mm"]:g} mm approach. Set the frontmost point {gap:.3f} mm
behind the obstacle datum, square to the centreline. Lane width is {2000 * course["lane_half_width_m"]:.1f} mm.
Mark the goal at X = {course["goal"]["x_min"] * 1000:.2f} mm. Use course.json for the shape and height constraints.

Use a stable enclosed bench, catch tray and end barriers beyond the measured course.
Clear people, loose items and unrelated receivers. Keep hands away from all drives.
Verify the physical power disconnect works without reaching across moving parts.
Stop for loose parts, cable snagging, loss of tracking, unexpected motion, heating,
stall, edge approach without room to stop or any loss of control. Record interventions.

The motor player requires a complete bridge identification line. It checks
acknowledgements and drops stale power refreshes. On a missing response
after a full command it attempts to float the outputs once and closes.
After a partial write it closes without appending bytes to an incomplete
command. A software stop or serial reply cannot establish that the receiver
stopped. Isolate power independently on any communication fault. Record the
interruption and recheck the setup before a new attempt.

## Stage the checks

1. Record the design hash, inventory deviations, actual mass, tyre condition, battery state,
   surface, lip, angle and landing length. Check every joint and freewheel with power off.
2. Run the dry player and compare to program.json. With the robot restrained and wheels
   clear, have the operator verify receiver and motor directions at minimum practical
   output, then confirm stop and loss-of-signal behaviour. Do not rely on the IR link
   as the only safety control. Inspect the motor stack and power limits before load.
3. Film a short contained flat run with a scale and two fiducials. Measure speed,
   brake latency and stopping distance. If uncertain or too long for the landing, hold
   the crossing and request another measurement. Do not alter the program silently.
4. Lock a wide side camera and an overhead view. Keep the full approach, far edge, a
   ruler and GO signal visible. Save native frame timing, the clip digest and command log.
   Test the unchanged configuration five times with resets, then one +1 mm lateral
   placement and one +50 ms post-launch timing challenge as separate conditions.
   Log failures, safety stops and unusable videos too. Never substitute a successful take.
5. Record first crossing by {course["time_limit_s"]:g} s, any broken joint, lane departure,
   tip and intervention. Record a separate contained-stop endpoint. Require every part
   to remain supported and upright for five seconds with the complete vehicle clear of
   both edges. Report crossing and stopping separately, including exact margins.
6. Keep each rebuild and program hash separate. A proposed simulator change is tested
   against later, independent, predeclared recordings before promotion. Compare new
   policies with matched inventory and quotas, count physical rebuilds separately
   from retries, and report uncertainty across builds rather than frames.

Copy trials.csv outside this folder for the log. Keep the package immutable.
If this package is marked dry-only, hardware execution is disabled. Otherwise
a live run requires a qualified operator present at the
disconnect, an approved bench, the exact serial device, the hash prefix in manifest.json
and a typed confirmation. The help screen lists the options. This guide authorizes no run.
"""


def bundle(path, task, build, folder, *, key, verdict, stress=None, convergence=None, repair=None):
    from .viewer_export import html

    task = check_input(task)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    require(not any(folder.iterdir()), "output folder is not empty")
    target = folder / "design.json"
    shutil.copyfile(path, target)
    check_binding(verdict, target, task["bench"], task["level"])
    require(verdict["passed"], "no official pass")
    if convergence is not None:
        require(convergence["stable"], "unstable integration")
    report = inspect(target, task)
    require(report["ok"], f"assembly failed current checks: {report['errors']}")
    d = read(target)
    course = courses.task(task["bench"], task["level"])
    items = inventory(report, task)
    steps = sequence(d, build.family, report)
    if build.family == "pair" or (repair is not None and build.family == "twin"):
        from .insertion import screen as insertion_screen

        report["insertion"] = insertion_screen(target, steps)
    if build.family == "rope":
        from .rope import verified_source

        save(folder / "historical.json", verified_source())
    controls = report["schedule"]
    has_print = build.family == "star"
    if has_print:
        from .printable import export

        export(folder)
    from .printable import course_files

    course_files(task["bench"], task["level"], folder)
    report["receiver_power"] = ir_mapping(Design.load(str(target)))["receivers"]
    title = (
        "Rope retest"
        if build.family == "rope"
        else "Star 8"
        if has_print
        else task["bench"].replace("_", " ").title() + " reference"
        if build.family == "catalog"
        else f"Ridge {build.wheelbase_mm}"
        if build.family == "pair"
        else build.family.title()
    )
    meta = {
        "title": title,
        "state": "Simulation verified · bench trial pending",
        "task": course["id"],
        "variant": key,
        "design_sha256": sha(target),
        "official_pass": True,
        "physical_pass": None,
        "stock_sha256": report["stock_digest"],
        "spec": build.key,
        "print_required": has_print,
        "dry_only": bool(report["warnings"]) or has_print or build.family in ("catalog", "rope"),
    }
    from .landing import attachment

    evidence = attachment(meta["design_sha256"], course["id"])
    if evidence is not None:
        meta["landing"] = evidence["summary"]
        save(folder / "landing.json", evidence)
    if meta["dry_only"]:
        meta["state"] = "Simulation verified · fit review required · dry run only"
    if repair is not None:
        meta.update(
            repair=repair,
            dry_only=True,
            title=key,
            state="Dry repair · reference Ramp 1 simulation only · custom course unverified",
        )
        save(folder / "repair.json", repair)
    table(folder / "inventory.csv", items)
    table(
        folder / "trials.csv",
        [
            {
                "design_sha256": meta["design_sha256"],
                **dict.fromkeys(
                    "build_id program_id trial condition start_gap_mm lateral_mm delay_ms mass_g voltage_V surface angle_deg "
                    "first_cross_s min_edge_margin_mm held_5s interventions outcome clip_sha256 notes".split(),
                    "",
                ),
            }
        ],
    )
    save(folder / "course.json", course)
    save(folder / "assembly.json", steps)
    save(folder / "program.json", controls)
    save(
        folder / "checks.json",
        {"mechanical": report, "judge": verdict, "stress": stress, "step_size": convergence},
    )
    (folder / "ASSEMBLY.md").write_text(guide(meta, d, steps, report))
    (folder / "TEST.md").write_text(test_plan(meta, course, report))
    notice = (ROOT / "NOTICE.md").read_text().replace("forge/viewer/fonts/OFL.txt", "OFL.txt")
    (folder / "NOTICE.md").write_text(notice)
    for file in ("LICENSE", "LICENSE-DATA", "LICENSE-BSD"):
        shutil.copyfile(ROOT / file, folder / file)
    shutil.copytree(ROOT / "real_world/firmware/ir_bridge", folder / "ir_bridge")
    shutil.copyfile(ROOT / "forge/control.py", folder / "control.py")
    shutil.copyfile(ROOT / "forge/viewer/fonts/OFL.txt", folder / "OFL.txt")
    from .trajectory import traces

    trajectory = traces(target, task, build)
    if trajectory:
        save(folder / "trajectories.json", trajectory)
    (folder / "viewer.html").write_text(
        html(meta, target, items, steps, report, verdict, stress, course, trajectory)
    )
    files = {p.relative_to(folder).as_posix(): sha(p) for p in sorted(folder.rglob("*")) if p.is_file()}
    save(folder / "manifest.json", {**meta, "files": files})
    verify(folder)
    return meta


def verify(folder):
    folder = Path(folder)
    manifest = read(folder / "manifest.json")
    expected = manifest["files"]
    for item, h in expected.items():
        path = folder / item
        require(
            path.resolve().is_relative_to(folder.resolve())
            and path.is_file()
            and not path.is_symlink()
            and sha(path) == h,
            f"damaged package member {item}",
        )
    required = {
        "design.json",
        "ASSEMBLY.md",
        "assembly.json",
        "viewer.html",
        "inventory.csv",
        "course.json",
        "TEST.md",
        "program.json",
        "control.py",
        "checks.json",
        "trials.csv",
        "ir_bridge/ir_bridge.ino",
    }
    require(required <= expected.keys(), "missing package files")
    design = folder / "design.json"
    require(sha(design) == manifest["design_sha256"] == expected["design.json"], "design binding failed")
    require(
        manifest["official_pass"] is True and manifest["physical_pass"] is None, "unverified evidence status"
    )
    checks = read(folder / "checks.json")
    c = read(folder / "course.json")
    require(checks["judge"]["passed"] and checks["mechanical"]["ok"], "invalid verification")
    check_binding(checks["judge"], design, c["bench"], c["level"])
    require(digest(c) == digest(courses.task(c["bench"], c["level"])), "nominal course drift")
    require(
        manifest["task"] == c["id"] and manifest["stock_sha256"] == checks["mechanical"]["stock_digest"],
        "task or inventory mismatch",
    )
    from .landing import attachment

    landing = attachment(manifest["design_sha256"], c["id"])
    if "landing" in manifest or "landing.json" in expected:
        require(
            landing is not None
            and "landing.json" in expected
            and manifest.get("landing") == landing["summary"]
            and read(folder / "landing.json") == landing,
            "landing evidence does not describe this robot",
        )
    if manifest["spec"].startswith("pair-") or "repair" in manifest:
        from .insertion import screen as insertion_screen

        steps = read(folder / "assembly.json")
        require(
            steps == sequence(read(design), manifest["spec"].split("-")[0], checks["mechanical"]),
            "wrong assembly sequence",
        )
        require(
            checks["mechanical"].get("insertion") == insertion_screen(design, steps),
            "missing or changed insertion checks",
        )
    if manifest["variant"] == PLANS["rope"]:
        from .rope import verified_source

        require(
            "historical.json" in expected and read(folder / "historical.json") == verified_source(),
            "retest records changed",
        )
        require(
            manifest["dry_only"] is True and checks["mechanical"]["receiver_power"]["rx"]["box"] == "battL",
            "rope reference must stay dry only",
        )
    if (
        checks["mechanical"]["warnings"]
        or manifest["print_required"]
        or manifest["spec"].startswith("designs/")
    ):
        require(manifest.get("dry_only") is True, "fit review required")
    if "repair" in manifest or "repair.json" in expected or (folder / "repair.json").exists():
        from .repair.kit import verify_target

        verify_target(folder, manifest, checks)
    elif checks["judge"]["verification"]["origin"] == "recorded":
        require(checks["judge"] == exact_verdict(design, c), "recorded judge drift")
    if manifest.get("print_required"):
        from .printable import register

        register()
        require("print/wheel.stl" in expected, "missing printable mesh")
    from robobuilder.real import schedule

    require(
        schedule(str(design), c["bench"], c["level"]) == read(folder / "program.json"), "IR schedule drift"
    )
    return manifest


def archive(folder, path):
    manifest = verify(folder)
    with ZipFile(path, "x") as z:
        for name in sorted([*manifest["files"], "manifest.json"]):
            entry = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            entry.create_system = 3
            z.writestr(entry, (Path(folder) / name).read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(path) as z:
        require(z.testzip() is None, "damaged ZIP")


def named(which, folder, work, *, rerun=False, inventory_path=None):
    key = PLANS[which]
    work = Path(work)
    work.mkdir(exist_ok=True, parents=True)
    task = read(ROOT / "examples" / {"star8": "stairs.json", "rope": "rope.json"}.get(which, "task.json"))
    if inventory_path:
        task["inventory"] = read(inventory_path)
    task = check_input(task)
    build, path = named_spec(key, work)
    check = inspect(path, task)
    require(check["ok"], str(check["errors"]))
    if which in ("star8", "rope"):
        verdict = exact_verdict(path, task, rerun=rerun)
        return bundle(path, task, build, folder, key=key, verdict=verdict)
    model = projected(path, build)
    d = read(path)
    course = terrain(task["bench"], task["level"], model, d.get("start_gap_mm"))
    program = d["motor_program"]
    stable = verify_convergence({"model": model, "course": course, "program": program})
    from .active import grid

    prior, _, _ = grid()
    screen_runs = simulate([record(model, course, program, world) for world, _, _ in prior.values()])
    stress = {
        "passes": sum(r["passed"] for r in screen_runs),
        "count": len(screen_runs),
        "purpose": "64 synthetic screening conditions, not a physical probability",
    }
    verdict = exact_verdict(path, task, rerun=rerun)
    return bundle(path, task, build, folder, key=key, verdict=verdict, stress=stress, convergence=stable)


def design_task(request, folder, work, *, rerun=False):
    result = screen(request, work)
    attempts = []
    for item in result["candidates"]:
        if not item["stress"]["nominal_pass"]:
            continue
        path = Path(work) / item["path"]
        convergence = verify_convergence(item)
        if not convergence["stable"]:
            attempts.append([item["key"], "step-size sensitivity"])
            continue
        verdict = exact_verdict(path, result["task"], rerun=rerun)
        attempts.append([item["key"], verdict])
        save(Path(work) / "verification.json", attempts)
        if verdict["passed"]:
            build = Build(item["family"], item["wheelbase_mm"], item["gears"])
            return bundle(
                path,
                result["task"],
                build,
                folder,
                key=item["key"],
                verdict=verdict,
                stress=item["stress"],
                convergence=convergence,
            )
    raise ValueError(f"No verified solution in budget. Inspect {Path(work) / 'screen.json'}.")


def motor_test(folder):
    require(
        sha(Path(folder) / "control.py") == sha(ROOT / "forge/control.py"),
        "refuse to execute an unknown or outdated controller",
    )
    from .control import load, command

    manifest, data = load(Path(folder))
    expected = [command(ev) for ev in data["ir"]]
    result = subprocess.run(
        [sys.executable, str(Path(folder) / "control.py"), "--dry-run"],
        text=True,
        capture_output=True,
        check=True,
    )
    require([l.split("s  ", 1)[-1] for l in result.stdout.splitlines()[:-1]] == expected, "dry-run drift")
    return result.stdout
