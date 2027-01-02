"""Build a deterministic, reviewable change set. A failed check never exports an actuator program."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

from forge.io import read, require, sha

from .challenge import check
from .design import initial
from .dynamics import Engine
from .evidence import explain, predicted
from .fabricate import fabrication
from .limits import holding_floor
from .rating import protect
from .rescue import revise
from .session import Rig, analyze, parse_trace, trace_csv
from .task import RAD


def binary(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def table(header, cols):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(header.split())
    for row in zip(*cols, strict=True):
        w.writerow([f"{x:.11f}" for x in row])
    return out.getvalue().encode()


def render(files):
    request = json.loads(files["Request.json"])
    rig = Rig.parse(json.loads(files["Task.json"]))
    z = parse_trace(rig, files["Observation.csv"].decode(), request["resolution_deg"])
    reply = (
        parse_trace(rig, files["Reply.csv"].decode(), request["resolution_deg"])
        if "Reply.csv" in files
        else None
    )
    engine = Engine(request["threads"])
    session = analyze(rig, z, engine=engine)
    d = session.choose(reading=request["gauge"], extra=reply, query=request["query"])
    fits = explain(engine, rig, [z]) if rig.contact and d.active and d.action != "measure" else None
    reviewed = revise(session, check(session, d, fits=fits), fits=fits)
    tolerance = request.get("rate_tolerance_pct", 7.0)
    reviewed = protect(session, reviewed, tolerance, fits=fits)
    d = reviewed.decision
    report = {
        "status": d.action,
        "source": request["kind"],
        "measurement": d.inquiry,
        "issue": d.refusal,
        "review": reviewed.report,
        "active_search_rows": list(d.active),
        "review_rows": reviewed.tests,
        "bench": "unverified",
        "rate_tolerance_pct": tolerance,
    }
    goal = rig.profile()[0]
    y = z.position
    text = [
        "# "
        + {
            "program": "Revise the position command",
            "rebuild": "Change the mechanism and command",
            "stop": "Stop here",
            "measure": "One more measurement",
            "keep": "Keep the installed program",
        }[d.action],
        "**Dry review only.** No physical execution, structural approval or permission to run a motor is included.",
        f"The target ends at {goal[-1] / RAD:g}°. The last visible shaft position was {y[np.isfinite(y)][-1] / RAD:.2f}°. Mean error over the {np.isfinite(y).sum()} available readings was {np.nanmean(abs(y - goal)) / RAD:.2f}°.",
    ]
    if "Camera.json" in files:
        text.append(
            "Video input uses "
            + request["kind"]
            + ". Check synchronization and angle calibration in Camera.json before using these predictions."
        )
    if session.bank:
        bank = session.bank
        q = predicted(engine, rig, bank.models, z)
        pred = engine.simulate(rig.motor, z.run, z.command, z.step)[0]
        report["search_models"] = bank.summary()
        report["nominal_error_deg"] = (
            float(np.nanmean(abs(pred - y)) / RAD) if np.isfinite(pred).all() else None
        )
        files["Diagnosis.csv"] = table(
            "t_s goal_deg observed_deg nominal_deg lowest_fit_deg highest_fit_deg",
            [rig.time, goal / RAD, y / RAD, pred / RAD, q.min(0) / RAD, q.max(0) / RAD],
        )
        if report["nominal_error_deg"] is not None:
            text.append(
                f"The nominal simulator missed this trace by {report['nominal_error_deg']:.2f}° on average. The best retained response missed by {min(bank.errors) / RAD:.2f}°. This is a fit on the input run. Possible responses include {', '.join(sorted(set(bank.laws)))}. Several causes may explain the same motion."
            )
    if session.proposal:
        p = session.proposal
        report["search"] = {
            k: p.report[k] for k in ("generated", "pairs", "simulations", "programs", "distinct", "retained")
        }
        report["exact_tracking_conflict"] = p.report["limits"]["common"]
        relevant = reviewed.models if len(reviewed.models) else session.bank.models
        limit = holding_floor(rig, relevant)
        report["holding_test"] = limit
        if limit["excluded"]:
            text.append(
                f"With no springs, {limit['excluded']} of {limit['worlds']} models lack the torque to hold the target even allowing favourable friction and entry speed. The smallest shortage across all models is {limit['least_shortfall_Nm']:.3f} N·m. A zero shortage leaves feasibility open."
            )
        text.append(
            f"Search considered {p.report['generated']} individual placements and {p.report['pairs']} pairs. It trialled {p.report['distinct']} distinct programs. Passing means satisfying the sampled models. A better or cheaper option could exist outside the search."
        )
    if "overload" in reviewed.report:
        text.append(
            f"The nominal choice exceeded a force limit with a {tolerance:g}% stiffer spring. The designer withheld that build and checked alternatives against the adjusted force limit."
        )
    if d.action == "measure" and d.inquiry and d.inquiry["kind"] == "workpiece":
        text.append(
            "The first stroke did not reach the possible contact zone. Repeating the same view cannot reveal the resisting torque there. This estimate of measurement value uses the initial set of designs, before the more expensive release checks."
        )
    if d.refusal:
        text.append(d.refusal)
    if "count" in reviewed.report:
        audit = reviewed.report
        text.append(
            f"Release check tested {audit['fits']} free-stroke fits across {audit['count']} combinations including gauge and contact boundaries. Between those samples behavior remains unknown."
        )
        if "refinement" in audit:
            text.append(
                f"The first search stopped. Matching spring curves to the remaining torque demand tested {audit['additional_programs']} new programs with {audit['additional_runs']} simulations and {audit['verification']} verification runs."
            )
        if "rejected" in audit:
            witness = audit["initial_worst"]
            if "criterion" in witness:
                text.append(
                    f"The first choice was rejected. A contact at {witness['contact_deg']:.3f}° and {witness['Nm']:.4f} N·m at the goal makes {witness['criterion']} reach {witness['ratio']:.2f} times its limit. The recorded evidence allows this combination."
                )
    ask = d.inquiry
    if ask and ask["requested"]:
        if ask["kind"] == "workpiece":
            text.append(
                f"Use the independent workpiece resistance at {ask['read_deg']:g}° with ±{ask['precision_Nm']:g} N·m accuracy. The quote is {ask['cost']:g} task units. The workpiece is measured separately from the arm."
            )
            if "answer" in ask:
                text.append(f"Reading supplied {ask['answer']['Nm']:g} N·m.")
            else:
                text.append(
                    f"Use an existing calibrated reading. Repeat the command with --gauge {ask['read_deg']:g} VALUE and a new --out folder. VALUE is the resisting torque magnitude in N·m. A qualified lab must decide whether and how to collect it."
                )
        else:
            text.append(
                "Match an existing trace to the reference in Probe.csv. The file identifies an observation only. Do not command the machine from it. Supply matching logged angles via --extra with a new --out folder."
            )
            files["Probe.csv"] = trace_csv(
                rig, np.array(ask["setpoint_rad"]), np.full(len(y), np.nan)
            ).encode()
    if d.action in ("rebuild", "program"):
        p = d.program(session.proposal)
        q, extra, ratios = reviewed.curves
        report["price"] = rig.price(p.eyes)
        report["limit_fractions"] = np.max(ratios, axis=0).tolist()
        text.append("## Proposed changes")
        for placement in p.verify(rig):
            e = placement["placement"]
            text.append(
                f"Fit {e['code']} in the {placement['plane_mm']} mm plane. Place the fixed eye at ({e['x']}, {e['y']}) mm and the moving eye {e['radius']} mm down the arm."
                + (" Use the raised bridge above the axle." if e["raised"] else "")
            )
        if not p.eyes:
            text.append("No part changes are required by this proposal.")
        text.append(
            f"Hardware costs {rig.price(p.eyes):g} of {rig.max_cost:g} task units. Change P from {rig.gains[0]:g} to {p.gains[0]:.8g} and D from {rig.gains[1]:g} to {p.gains[1]:.8g}. Use the 100 Hz reference in Motor.json. "
            + (
                f"The outer correction uses a shaft reading at each tick, rate {p.integral:g} per second, one tick ahead, bounded at ±15°."
                if p.integral
                else "The reference is fixed."
            )
        )
        text.append(
            "Review Assembly.md, Inventory.json and Test-plan.md together. Predicted.csv uses one common model for the entire example and reports separate bounds across the models. Run `python3 -I Player.py` here to check the dry commands. No hardware driver is supplied."
        )
        if p.eyes:
            text.append(
                f"The spring force screen allows up to {tolerance:g}% extra stiffness at the worst span, including the 1.5 mm aggregate span allowance. This does not bound changes in motion. Verify actual rates, preload, strength and fit independently."
            )
        files.update(fabrication(rig, p))
        files["Motor.json"] = binary(p.record())
        files["Player.py"] = Path(__file__).with_name("player.py").read_bytes()
        issued = extra[0, :, 4] if extra.shape[-1] == 6 else p.command
        files["Predicted.csv"] = table(
            "t_s goal_deg angle_deg issued_deg low_deg high_deg drive_Nm spring_Nm",
            [
                rig.time,
                goal / RAD,
                q[0] / RAD,
                issued / RAD,
                q.min(0) / RAD,
                q.max(0) / RAD,
                extra[0, :, 1],
                extra[0, :, 2],
            ],
        )
    report["forward_runs"] = engine.runs
    files["Decision.json"] = binary(report)
    files["Start.md"] = ("\n\n".join(text) + "\n").encode()
    return files


def write(files, dst, archive=None):
    require(not dst.exists() and not dst.is_symlink(), "choose a fresh output folder")
    if archive:
        require(
            not archive.exists()
            and not archive.is_symlink()
            and dst.resolve() not in archive.resolve().parents
            and dst.resolve() != archive.resolve(),
            "choose a fresh ZIP outside the kit",
        )
    manifest = {name: hashlib.sha256(body).hexdigest() for name, body in files.items()}
    files = dict(files, **{"Manifest.json": binary(manifest)})
    dst.mkdir(parents=True, exist_ok=False)
    for name, body in files.items():
        with (dst / name).open("xb") as f:
            f.write(body)
    if archive:
        archive.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(archive, "x") as zipf:
            for name, body in sorted(files.items()):
                zipf.writestr(ZipInfo(name), body, compress_type=ZIP_DEFLATED, compresslevel=9)


def build(args):
    spec = read(args.task)
    rig = Rig.parse(spec)
    content = {"Task.json": binary(spec)}
    kind = "provided CSV"
    noise = args.noise
    if args.video:
        from .camera import recover

        require(args.camera, "provide --camera for a video")
        meta = read(args.camera)
        q, track = recover(args.video, meta, rig)
        u = initial(rig).command
        if args.commands:
            data = read(args.commands)
            require(
                type(data) is list
                and len(data) == len(rig.time)
                and all(type(n) in (float, int) for n in data),
                "supply a JSON list of 100 Hz commanded degrees",
            )
            u = np.radians(data)
        content["Observation.csv"] = trace_csv(rig, u, q).encode()
        content["Camera.json"] = binary({"calibration": meta, "sha256": sha(args.video), "track": track})
        kind = (
            "provided video with logged commands"
            if args.commands
            else "provided video assuming the initial task command"
        )
        if args.noise is None:
            noise = 0.55
    else:
        require(not args.camera and not args.commands, "use --camera and --commands with a video")
        content["Observation.csv"] = args.trace.read_bytes()
    if args.extra:
        content["Reply.csv"] = args.extra.read_bytes()
    content["Request.json"] = binary(
        {
            "query": not args.no_query,
            "threads": args.threads,
            "rate_tolerance_pct": args.rate_tolerance,
            "resolution_deg": 0.23 if noise is None else noise,
            "kind": kind,
            "gauge": dict(zip(("angle_deg", "Nm"), args.gauge, strict=True)) if args.gauge else None,
        }
    )
    result = render(content)
    write(result, args.out, args.zip)
    print(result["Start.md"].decode(), args.out)


def verify(folder):
    require(
        folder.is_dir()
        and not folder.is_symlink()
        and all(p.is_file() and not p.is_symlink() for p in folder.iterdir()),
        "expected a plain kit folder",
    )
    checks = read(folder / "Manifest.json")
    require({p.name for p in folder.iterdir()} == set(checks) | {"Manifest.json"}, "missing or extra file")
    for k, h in checks.items():
        require(sha(folder / k) == h, "modified " + k)
    allowed = ("Task.json", "Request.json", "Observation.csv", "Reply.csv", "Camera.json")
    files = {k: (folder / k).read_bytes() for k in allowed if k in checks}
    if "Camera.json" in files:
        from .camera import Track

        d = read(folder / "Camera.json")["track"]
        rig = Rig.parse(read(folder / "Task.json"))
        tracker = Track(
            np.array(d["angle_deg"], float),
            np.array(d["confidence"]),
            d["radius_px"],
            d["sample_hz"],
            d["radial_boundary_fraction"],
        )
        trace = parse_trace(
            rig, files["Observation.csv"].decode(), read(folder / "Request.json")["resolution_deg"]
        )
        require(
            np.allclose(
                tracker.positions(rig.time), trace.position, equal_nan=True, rtol=0.0, atol=0.00006 * RAD
            ),
            "angle recovery differs",
        )
    content = render(files)
    require(
        set(content) == set(checks) and all((folder / k).read_bytes() == b for k, b in content.items()),
        "reproduction differs on this platform",
    )
    print("Verified", len(content), "files and reproduced", read(folder / "Decision.json")["status"])
