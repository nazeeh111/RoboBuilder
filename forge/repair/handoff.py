"""A single offline path from a failed side view to a checked change, or a stop."""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import asdict
from pathlib import Path

from forge.assembly import sequence
from forge.design import inspect
from forge.io import digest, read, require, save, sha
from forge.package import bundle, motor_test, verify
from forge.repair.board import Board, elevation
from forge.repair.chassis import HERE
from forge.repair.delta import apply, exchange
from forge.repair.engine import drawing, library, propose
from forge.repair.guard import audit as review_choice
from forge.repair.kit import construct, lookup, scope, task
from forge.repair.video import CALIBRATION, Observation, decode

CASES = {
    "ridge": "deck",
    "new": "first",
    "wheel": "wheel-camera",
    "compact": "compact-camera",
    "field": "field-camera",
}
ACTIONS = {"stop": "Stop and inspect", "patch": "Motor patch", "rebuild": "Rebuild"}
FORMAT = "robobuilder-repair-1"


def example(case):
    """Load only the first run. Retain the actual shortened drawing for rendering only."""
    for kind, filename in CASES.items():
        path = HERE / (filename + ".json")
        if not path.exists():
            continue
        record = read(path).get(case)
        if record is None:
            continue
        first = record["start"]
        require(kind == scope(first), "incorrect recording")
        if kind == "ridge":
            board = drawing(kind, {"surface": "ramp", "landing_mm": 352})
            film = drawing(kind, {"surface": "ramp", "landing_mm": record["landing_mm"]})
            failed = read(HERE / "first-failed.json")[case]
        elif kind == "field":
            board = film = drawing(kind, record["drawing"])
            failed = record["first_result"] != "pass"
        else:
            fields = (
                ("surface", "landing_mm", "dimension")
                if kind in ("wheel", "compact")
                else ("surface", "landing_mm")
            )
            board = film = drawing(kind, {k: record[k] for k in fields})
            failed = record["first_result"] != "pass"
        return first, board, film, record, failed
    raise ValueError("unknown first attempt. Try deck02/283 or deck07/283")


def simulated(case, folder, *, display=True):
    from checks.motion.render import capture

    first, draw, film, record, failed = example(case)
    path = folder / "first-SIM.mp4"
    model = library(scope(first))[0][first]["model"]
    calibration = CALIBRATION
    if scope(first) == "field":
        from checks.motion.optics import film as acquire

        obs, _ = acquire(path, film, model, record["poses"], record["calibration"], display=display)
        calibration = record["calibration"]["camera"]
    else:
        obs = capture(path, film, model, record["poses"], display=display)
    require(
        list(obs.x) == record["decoded"] and list(obs.flags) == record["flags"],
        "local codec changed the observed motion. Use the pinned video decoder",
    )
    return (
        first,
        draw,
        obs,
        {
            "source": "synthetic",
            "case": case,
            "video_sha256": sha(path),
            "camera": calibration,
            "failed": failed,
        },
    )


def measured(video, setup):
    require(
        set(setup) == {"camera", "drawing", "first", "failed"} and type(setup["failed"]) is bool,
        "setup requires exactly camera, drawing, first and a boolean failed",
    )
    key = setup["first"]
    require(isinstance(key, str), "supply a qualified first program")
    draw = drawing(scope(key), setup["drawing"])
    cal = setup["camera"]
    require(isinstance(cal, dict) and set(cal) == set(CALIBRATION), "missing calibration")
    before = sha(video)
    obs = decode(video, cal)
    require(sha(video) == before, "the recording changed during decoding")
    # Never infer actual physical origin, intervention-free passage or hardware success from a file.
    return (
        key,
        draw,
        obs,
        {"source": "local, unverified", "video_sha256": before, "camera": cal, "failed": setup["failed"]},
    )


def recipe(key, draw, provenance):
    return {
        "first": key,
        "camera": provenance["camera"],
        "failed": provenance["failed"],
        "drawing": elevation(draw) if isinstance(draw, Board) else asdict(draw),
    }


def plan(key, draw, obs, mode, inventory, failed):
    # The failure flag solely enables a one-shot intervention. It does not rank candidates.
    if not failed:
        require(key in library(scope(key))[0], "unknown start")
        return {
            "first": key,
            "mode": mode,
            "inventory": inventory,
            "action": "stop",
            "chosen": None,
            "physical_pass": None,
            "target_pass": None,
            "why": "No failed start was reported. Preserve the robot and review the trial first.",
        }
    return propose(key, obs, draw, mode, inventory)


def lines(commands):
    return " · ".join(f"{v['t']:.2f} s → {v['level']}" for v in commands)


def parts_text(counts):
    return ", ".join(f"{counts[k]} × {k}" for k in sorted(counts)) or "none"


def guide(d, capture, change, independent):
    source = (
        "Simulation replay" if capture["source"] == "synthetic" else "Local recording of unverified origin"
    )
    dest = d.get("chosen")
    rejected = (independent["reference"] or {}).get("status") == "hold"
    text = [
        "# Stop · rejected proposal for dry comparison only" if rejected else f"# {ACTIONS[d['action']]}",
        "",
        f"**{source}. Dry review only.** No physical success or custom-course pass is inferred.",
        "",
        f"Starting program `{d['first']}`" + (f" → `{dest}`" if dest else ""),
        "",
        d["why"],
        "",
    ]
    if independent["reference"] is not None:
        ref = independent["reference"]
        text += ["**" + ref["message"] + "**", ""]
        if ref["cases"]:
            text += [
                "| Stock Ramp 1 simulation | Brake fired | First support loss | Held 5 s |",
                "|---|---:|---:|---|",
            ]
            for c in ref["cases"]:
                loss = "—" if c["first_loss_s"] is None else f"{c['first_loss_s']:g} s"
                brake = "—" if c["brake_s"] is None else f"{c['brake_s']:g} s"
                text += [f"| {c['label']} | {brake} | {loss} | {'Yes' if c['held'] else 'No'} |"]
            text += [
                "",
                "The independent 100 Hz check uses all four wheel centres on the 352 mm stock landing and a final rest test. It cannot certify full tyre support on the requested board.",
                "",
            ]
    if independent["ruler"]["warning"]:
        text += ["**" + independent["ruler"]["warning"] + "**", ""]
    if d.get("starting_reference_pass") is False:
        text += [
            "The input robot stalled in the independent Ramp 1 check. It is included only to diagnose the failed configuration. Every issued target must pass the original three runs.",
            "",
        ]
    if "motion" in d:
        s = d["motion"]
        frame = s["approach_frame"]
        arrival = f"frame {frame} ({frame / 8:g} s)" if frame is not None else "no crossing"
        text.extend(
            [
                "## What the camera saw",
                "",
                (
                    f"200 mm at {arrival}. Peak {s['peak_mm']} mm at {s['peak_frame'] / 8:g} s. "
                    f"Final position {s['last_mm']} mm after {s['horizon_s']:g} s. "
                    f"Rollback {s['rollback_mm']} mm. The nominal rear-clearance target for this marker is {s['target_mm']:g} mm."
                ),
                "",
            ]
        )
    if "before" in d:
        w = d["before"]
        text += [
            (
                f"Static section check at X = {w['station_mm']:g} mm. The nearest part is `{w['part']}`. "
                f"The minimum predicted gap goes from {w['gap_mm']:g} to {d['larger']['gap_mm']:g} mm with larger wheels. "
                "A negative gap means predicted interference. Pitch and tyre deformation remain uncertain."
            ),
            "",
        ]
    if "geometry_note" in d:
        text += [d["geometry_note"], ""]
    if d.get("excluded_for_stock"):
        text += [
            "Programs excluded by the supplied counts are listed in decision.json with the missing quantities.",
            "",
        ]
    if not change:
        text += [
            "## Hold this build",
            "",
            "Leave it unpowered. Do not spend another chassis on this evidence. No target program is issued.",
            "",
        ]
        return "\n".join(text)
    a, b = change["program_before"], change["program_after"]
    dt = round((b[-1]["t"] - a[-1]["t"]) * 1000)
    text += [
        "## Motor change",
        "",
        f"- Previous command for all motors · {lines(a)}",
        f"- New command for all motors · {lines(b)}",
        f"- Brake shift · {dt:+d} ms. Start gap from the leading edge · {d['source_gap_mm']:g} → {d['gap_mm']:g} mm.",
        "",
        "Take the complete revised timeline. Output signs already account for motor orientation.",
        "",
        "| From GO | IR channel | Output A | Output B |",
        "|---:|---:|---:|---:|",
        *[f"| {e['t']:.2f} s | {e['ch']} | {e['A']} | {e['B']} |" for e in change["next"]],
        "",
        "## Parts and order",
        "",
        f"Keep {change['reused']} of {change['source_parts']} stock pieces. The result uses {change['target_parts']} pieces.",
        "",
        f"- Pick · {parts_text(change['pick'])}",
        f"- Return · {parts_text(change['return'])}",
        "",
        *[f"{i}. {t}" for i, t in enumerate(change["steps"], 1)],
        "",
        "## Verify before any trial",
        "",
        (
            "Open `after/viewer.html` for the part-by-part guide. "
            "Run `python3 after/control.py --dry-run` from this folder. "
            "Check `after/TEST.md` for the target and hold criteria. No powered operation is available."
        ),
        "",
        (
            "`patch.json` tests the starting design digest and each changed field. "
            "`exchange.json` includes every origin change, stock return, command and applicable path screen. "
            "The three reference trajectories and C++ previews in the kit cover stock Ramp 1 only."
        ),
        "",
    ]
    return "\n".join(text)


def link(d):
    return {
        "source": d["first"],
        "target": d["chosen"],
        "source_sha256": d["original_sha256"],
        "gap_mm": d["gap_mm"],
        "drawing": d["drawing"],
        "inventory": d["inventory"],
        "decision_sha256": digest(d),
    }


def differences(d, base, after):
    stock = task(d["inventory"])
    with tempfile.TemporaryDirectory() as tmp:
        b0, p0 = construct(d["first"], Path(tmp) / "source")
        b1, p1 = construct(d["chosen"], Path(tmp) / "target")
        require(
            sha(base) == sha(p0) == d["original_sha256"] and sha(after) == sha(p1),
            "unrecognized design bytes",
        )
        r0 = inspect(p0, stock)
        r1 = inspect(p1, stock)
        require(
            r0["ok"] and not r0["warnings"] and r1["ok"] and not r1["warnings"], "condition failed on a build"
        )
        patch, change = exchange(p0, p1, b0, b1, r0, r1)
        require((change["kind"] == "program") == (d["action"] == "patch"), "not a program-only change")
        return patch, change, sequence(read(p0), b0.family, r0)


def members(folder):
    items = {}
    for p in sorted(folder.rglob("*")):
        require(not p.is_symlink(), "unexpected link inside the repair")
        if p.is_file() and p != folder / "receipt.json":
            items[p.relative_to(folder).as_posix()] = sha(p)
    return items


def generate(folder, data, mode, inventory):
    key, draw, obs, source = data
    decision = plan(key, draw, obs, mode, inventory, source["failed"])
    save(folder / "setup.json", recipe(key, draw, source))
    save(folder / "decision.json", decision)
    save(folder / "observation.json", {"capture": source, "x_5mm": list(obs.x), "flags": list(obs.flags)})
    change = None
    with tempfile.TemporaryDirectory() as tmp:
        _, base = construct(key, Path(tmp) / "before")
        shutil.copyfile(base, folder / "before.json")
        if decision.get("chosen"):
            target = decision["chosen"]
            b, p = construct(target, Path(tmp) / "after")
            verdict = lookup(target, p)
            patch, change, steps = differences(decision, base, p)
            save(folder / "patch.json", patch)
            save(folder / "exchange.json", change)
            save(folder / "before-assembly.json", steps)
            bundle(
                p, task(inventory), b, folder / "after", key=target, verdict=verdict, repair=link(decision)
            )
            motor_test(folder / "after")
    independent = review_choice(decision, obs, draw, sha(folder / "after/design.json") if change else None)
    save(folder / "diagnostics.json", independent)
    (folder / "CHANGE.md").write_text(guide(decision, source, change, independent))
    save(
        folder / "receipt.json",
        {"format": FORMAT, "files": members(folder), "physical_pass": None, "target_pass": None},
    )
    return decision


def audit(folder, video=None):
    folder = Path(folder)
    doc = read(folder / "receipt.json")
    require(
        doc == {"format": FORMAT, "files": members(folder), "physical_pass": None, "target_pass": None},
        "damaged or extra repair files",
    )
    record = read(folder / "observation.json")
    d = read(folder / "decision.json")
    s = read(folder / "setup.json")
    source = record["capture"]
    key = s["first"]
    obs = Observation(tuple(record["x_5mm"]), tuple(record["flags"]))
    if source["source"] == "synthetic":
        first, draw, _, row, failed = example(source["case"])
        require(
            first == key
            and failed == s["failed"]
            and row["decoded"] == list(obs.x)
            and row["flags"] == list(obs.flags),
            "wrong first film",
        )
        video = folder / "first-SIM.mp4"
    else:
        require(source["source"] == "local, unverified", "unrecognized claim")
        draw = drawing(scope(key), s["drawing"])
    require(recipe(key, draw, source) == s, "different setup")
    if video is not None:
        require(
            sha(video) == source["video_sha256"] and decode(video, source["camera"]) == obs, "video changed"
        )
    expected = plan(key, draw, obs, d["mode"], d["inventory"], s["failed"])
    require(digest(expected) == digest(d), "decision changed")
    base = folder / "before.json"
    require(sha(base) == library(scope(key))[0][key]["sha256"], "different original")
    change = None
    if d["chosen"]:
        meta = verify(folder / "after")
        require(meta.get("repair") == link(d), "decision does not describe kit")
        target = folder / "after/design.json"
        patch, change, steps = differences(d, base, target)
        require(
            patch == read(folder / "patch.json")
            and change == read(folder / "exchange.json")
            and steps == read(folder / "before-assembly.json"),
            "incorrect exchange",
        )
        require(apply(base, patch) == read(target), "patch failed")
        motor_test(folder / "after")
    else:
        require(
            d["action"] == "stop"
            and set(doc["files"])
            <= {
                "CHANGE.md",
                "decision.json",
                "diagnostics.json",
                "observation.json",
                "before.json",
                "setup.json",
                "first-SIM.mp4",
            },
            "stop contains a proposed action",
        )
    independent = review_choice(d, obs, draw, sha(folder / "after/design.json") if change else None)
    require(read(folder / "diagnostics.json") == independent, "incorrect secondary checks")
    require(
        (folder / "CHANGE.md").read_text() == guide(d, source, change, independent), "incorrect instructions"
    )
    return d


def run(out, *, case=None, video=None, setup=None, mode="auto", inventory="upstream"):
    out = Path(out)
    require(
        (case is not None) != (video is not None) and (setup is not None) == (video is not None),
        "choose a case or a local MP4 with --setup",
    )
    require(not out.is_symlink() and not out.exists(), "use a new repair directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dry-repair-") as tmp:
        folder = Path(tmp) / "repair"
        folder.mkdir()
        data = simulated(case, folder) if case is not None else measured(video, setup)
        result = generate(folder, data, mode, inventory)
        require(audit(folder, video) == result, "repair replay mismatch")
        require(not out.exists(), "destination changed")
        # Some shared drives and managed workspaces permit file creation but
        # reject directory renames. Write the completion record last.
        out.mkdir()
        document = read(folder / "receipt.json")
        for name in sorted(document["files"]):
            dest = out / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            require(dest.resolve().is_relative_to(out.resolve()), "unexpected output path")
            with (folder / name).open("rb") as src, dest.open("xb") as dst:
                shutil.copyfileobj(src, dst)
        require(members(out) == document["files"], "output copy changed")
        with (out / "receipt.json").open("xb") as f:
            f.write((folder / "receipt.json").read_bytes())
    return result


def reproduce(folder, before, output):
    d = audit(folder)
    require(d["chosen"], "stop has no patch")
    require(not output.exists(), "choose a new destination")
    patched = apply(before, read(folder / "patch.json"))
    correct = folder / "after/design.json"
    require(patched == read(correct), "target version differs")
    with output.open("xb") as f:
        f.write(correct.read_bytes())
    require(sha(output) == sha(correct), "output differs")
    return sha(output)
