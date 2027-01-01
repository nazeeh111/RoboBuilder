"""Produce and independently replay a byte-bound unmarked camera decision and dry assembly packet."""

from __future__ import annotations

import json
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from checks.motion.height import held
from checks.motion.mount_test import REFERENCE
from checks.motion.passage_gate import GATE, large
from forge.assembly import sequence
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.judge import check_binding
from forge.package import inventory, table, wire_text
from forge.repair.bare_frame import INITIAL
from forge.repair.beam import TIMES
from forge.repair.delta import apply, operations, wheel_paths
from forge.repair.kit import task
from forge.repair.mount import SMALL
from forge.repair.mount_parts import design, reference
from forge.repair.passage import SPAN, TWIN, capture, resolve
from forge.repair.restart import NOTICE
from forge.repair.rise import action as height_policy

VERSION = "passage-1"

REASONS = {
    "stop": "No dependable passage. Leave the robot unpowered. Check contrast, blockage, camera position and whether the whole landing was visible.",
    "remeasure": "The suggested change depends on a click. Check the listed positions in the wheel plane and repeat the measurement.",
    "watch": "Keep all parts. The initial film cannot predict a change of speed. Check the landing again in a separate recording of this setup.",
    "inspect": "Disconnect power. Check both M motor joints against both rails, especially the rear saddle. Stop on a loose joint, damaged part, jammed gear or uncertain wheel path.",
    "height": "Measure vertical rise from the floor to the landing within 3 mm. A reading in the uncertainty band needs an independent check. Do not guess a wheel change.",
    "wheel": "Inspect the four-wheel exchange on paper. Keep the original axles and gears. A new reading is needed for the smaller wheels. No power or timing authorization.",
    "stock": "The four required small wheels are unavailable. Keep the original assembly. Inventory includes the installed parts.",
    "patch": "Keep the chassis, wiring, level 6 and gap. Replace only the brake time in the dry comparison. Three reference stops held. The intended course and physical fit still need testing.",
    "unchanged": "The measured choice is still 3.05 s. Keep the current program and inspect delivery delay and stopping margin.",
    "review": "The measured time failed the stock crossing or stop check. Keep the original program. This is a simulation comparison only.",
    "radius": "All three small-wheel references failed the original height check. The radius-aware stop is reported separately. Keep this as an unpowered fit comparison.",
}

TEST = """# Dry test plan

Keep power disconnected. This packet never opens a port. Inspect the
decision and exact source before examining any proposed change. Confirm
the hub coordinates, rotation, backlash, shaft retention and cable slack
against ASSEMBLY.md. Reject all loose joints. No print is required.

Run python3 control.py --dry-run inside this directory. Compare the two
event times and receiver outputs with program.json when present. Re-run
the project verifier with the original clips. Check GO manually. The
first frame must show a clear landing before the robot arrives. The two
reference points must be 352 mm apart at the projected near-wheel plane.
A virtual line tests image change, not wheel support.

Prior to any authorized hardware trial, an operator must verify the
actual tyre footprint, grip and loaded radius. Use a contained bench,
physical disconnect and independent catch. Measure total camera,
processing, transmitter and brake latency on an isolated stand. Confirm
safe behavior on failed detections and power loss. A 125 ms allowance
is a simulation assumption. A clip alone is not a real-time controller.

Compare the original, video-derived and unchanged repeat in randomized
matched trials. Preserve the video, exact build, battery state, actual
command receipt and operator interventions. Have an independent observer
judge full support, wheel contact and stability for five seconds. Charge
all trials, readings and assemblies, including failures. The simulator
tested wheel centres, so a tyre can still overhang. No powered test
or improvement in physical performance is certified here.
"""

WHEEL_TEXT = """# Inspect the smaller-wheel option

Use only after checking the intact unpowered chassis. A missed line can
also be caused by a stall, poor contrast or miscalibration. If the frame
is loose or damaged, stop. Do not treat a wheel change as a joint repair.

1. Support the two beams with the tyres clear. Keep the receiver, both M
   motors, wires, shafts, half bushes, gears and deck installed.
2. Centre each long axle at Y = 0 mm. Pull all four 32020c01 wheels out
   along their axles. Hold the axles steady. Return the wheels as a set.
3. Fit four complete 56145c01 wheels from the outside at Y = ±50 mm,
   yaw 0°. Keep the original X positions. All 27 other pieces stay put.
4. The hub centres drop from 31.32 to 21.60 mm on the floor. Check both
   motor mounts, ground clearance, gear mesh, side play and full free
   rotation. Stop if any housing or gear can contact the course.
5. A simulated comparison uses level 7 from GO, a 25 mm gap and one of
   3.12, 3.35 and 3.66 s. Do not transfer a large-wheel reading. These
   files failed the original final-height screen. A separate size-aware
   check cannot approve the experiment physically. No hardware command.
"""


def pretty(obj):
    return json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n"


def assembly(name, d, steps, paths, schedule):
    source = {p["part"]: p["from"] for p in paths["placements"]}
    parts = {p["name"]: p for p in d["parts"]}
    lines = [
        f"# {name} · 31 pieces · dry assembly",
        "",
        "Isolate power. Check inventory.csv including installed parts. No printing. Use a flat jig.",
        "X points forward. Y points left. Z points up. Coordinates are model origins in mm. Stud pitch is 8 mm.",
        "Use a 25 mm initial gap from the leading edge. Commands are reviewed separately.",
        "",
        paths["scope"],
        "",
    ]
    for step in steps:
        lines.extend(
            [
                f"## {step['number']}. {step['title']}",
                "",
                step["action"],
                "",
                "| Instance | Part | Approach | X | Y | Z | Yaw | Spin |",
                "|---|---|---|---:|---:|---:|---:|---:|",
            ]
        )
        for key in step["parts"]:
            p = parts[key]
            lines.append(
                "| "
                + " | ".join(
                    map(
                        str,
                        [
                            key,
                            p["part"],
                            source[key],
                            *p["pos_mm"],
                            p.get("yaw_deg", 0),
                            p.get("spin_deg", 0),
                        ],
                    )
                )
                + " |"
            )
        lines.extend(["", "Check · " + step["check"], ""])
    return "\n".join(
        [
            *lines,
            "## Wiring",
            "",
            *wire_text(schedule),
            "",
            "Never use a recording to control a robot. Read TEST.md and the separate stop checks.",
            "",
        ]
    )


def hardware_files(frame, b, p, stock):
    r = inspect(p, stock)
    require(
        r["ok"] and not r["warnings"] and sum(r["bom"].values()) == 31,
        "check parts, availability or attachment",
    )
    d = read(p)
    steps = sequence(d, b.family, r)
    access = screen(p, steps)
    require(len(access["placements"]) == 31, "incomplete installation")
    table(p.parent / "inventory.csv", inventory(r, stock))
    return {
        "inventory.csv": (p.parent / "inventory.csv").read_text(),
        "assembly.json": pretty(steps),
        "paths.json": pretty(access),
        "ASSEMBLY.md": assembly(frame, d, steps, access, r["schedule"]),
    }, r


def bank(home, frame, stock="upstream", selected=None):
    require(frame in SPAN, "unsupported axle span")
    request = task(stock)
    b, source = large(frame, INITIAL, home / "source")
    parts, initial = hardware_files(frame, b, source, request)
    before = read(source)
    common = {
        "before.json": source.read_text(),
        **parts,
        "TEST.md": TEST,
        "control.py": Path(__file__).with_name("passage_control.py").read_text(),
        **{k: (ROOT / k).read_text() for k in NOTICE},
    }
    gates = read(GATE)[frame]
    check_binding(gates[str(INITIAL)]["judge"], source, "ramp", 1)
    common["before-check.json"] = pretty(gates[str(INITIAL)])
    cabinet = {
        "common": common,
        "sha256": sha(source),
        "large": {},
        "small": {},
        "change": {},
    }
    small_allowed = frame in TWIN and request["inventory"].get("56145c01", 0) >= 4
    cabinet["small_available"] = small_allowed
    for small in (False, True):
        if small and not small_allowed:
            continue
        times = SMALL if small else TIMES
        if selected is not None:
            times = [t for t in times if (small, t) in selected]
        for ms in times:
            place = home / ("small" if small else "large") / str(ms)
            if small:
                builder, p = design(frame, True, 7, ms, place)
                proof = reference(frame, ms)
                records = read(REFERENCE)["runs"]
                stops = {k.split("/")[-1]: v for k, v in records.items() if k.startswith(f"{frame}/{ms}/")}
            else:
                builder, p = large(frame, ms, place)
                proof = gates[str(ms)]["judge"]
                stops = gates[str(ms)]["stops"]
            check_binding(proof, p, "ramp", 1)
            require(set(stops) == {"nominal", "offset", "late"}, "missing stop checks")
            if small:
                require(
                    all(r["design_sha256"] == sha(p) for r in stops.values()),
                    "stop proof mismatch",
                )
            target = read(p)
            next_check = inspect(p, request)
            require(next_check["ok"] and not next_check["warnings"], "unavailable target")
            if small:
                expected = Counter(initial["bom"])
                del expected["32020c01"]
                expected["56145c01"] = 4
                require(
                    Counter(next_check["bom"]) == expected and initial["bom"]["32020c01"] == 4,
                    "wrong wheel count",
                )
                for u, v in zip(before["parts"], target["parts"], strict=True):
                    wheel = "_wheel_" in u["name"]
                    pos = u["pos_mm"]
                    want = {**u, "pos_mm": [*pos[:2], round(pos[2] - 9.72, 3)]}
                    if wheel:
                        want["part"] = "56145c01"
                    require(v == want, "unexpected installation change")
                if not cabinet["change"]:
                    h, _ = hardware_files(frame, builder, p, request)
                    cabinet["change"] = {
                        "WHEELS.md": WHEEL_TEXT,
                        "wheel-paths.json": pretty(
                            {"remove": wheel_paths(source), "install": wheel_paths(p)}
                        ),
                        **{"revised/" + k: v for k, v in h.items()},
                    }
            else:
                require(
                    {**before, "motor_program": target["motor_program"]} == target,
                    "changed hardware",
                )
            patch = {
                "source_sha256": sha(source),
                "target_sha256": sha(p),
                "target_digest": digest(target),
                "operations": list(operations(before, target)),
            }
            require(apply(source, patch) == target, "unusable patch")
            reference_info = {
                "judge": proof,
                "stops": {
                    k: {
                        q: r[q]
                        for q in (
                            "complete",
                            "crossed",
                            "held",
                            "brakes",
                            "window",
                            "goal_s",
                        )
                    }
                    for k, r in stops.items()
                },
            }
            slot = {
                "stock_crossed": proof["passed"],
                "stock_holds": sum(v["held"] for v in stops.values()),
                "tight_holds": sum(held(v, "tight") for v in stops.values()) if small else None,
                "sha256": sha(p),
                "files": {
                    "design.json": p.read_text(),
                    "program.json": pretty(next_check["schedule"]),
                    "patch.json": pretty(patch),
                    "stock-check.json": pretty(reference_info),
                },
            }
            cabinet["small" if small else "large"][str(ms)] = slot
    return cabinet


def request(frame, first, rise, intact, available):
    if first["status"] == "remeasure":
        return "remeasure"
    if first["status"] == "time":
        return "watch"
    if first["nominal"]["reason"] != "timeout" or frame not in TWIN:
        return "stop"
    if not intact:
        return "inspect"
    receipt = height_policy(first["nominal"], lambda: rise)
    if receipt["action"] is None:
        return "height"
    if receipt["action"] == "wheels":
        return "wheel" if available else "stock"
    return "watch"


def decision(cabinet, frame, first, retry=None, *, rise=None, intact=False):
    require(type(intact) is bool, "confirm the inspection")
    require(
        not (intact or rise is not None) or (first["status"] == "inspect" and intact),
        "use --intact and a rise only after a missed line on D112 or SF104 and an unpowered inspection",
    )
    initial = request(frame, first, rise, intact, cabinet["small_available"])
    action = initial
    ms = None
    small = initial == "wheel"
    option = None
    if retry:
        require(
            initial in ("watch", "wheel") and retry["small"] == small,
            "unexpected retry recording",
        )
        require(
            retry.get("sha256") != first.get("sha256"),
            "use a different recording for the retry",
        )
        ms = retry["ms"]
        if ms is None:
            action = "remeasure" if retry["status"] == "remeasure" else "stop"
        else:
            option = cabinet["small" if small else "large"][str(ms)]
            if small:
                action = "radius"
            elif ms == INITIAL:
                action = "unchanged"
            elif option["stock_crossed"] and option["stock_holds"] == 3:
                action = "patch"
            else:
                action = "review"
    return {
        "format": VERSION,
        "frame": frame,
        "dry_only": True,
        "physical_pass": None,
        "target_pass": None,
        "source_sha256": cabinet["sha256"],
        "target_sha256": option["sha256"] if option else None,
        "initial": initial,
        "action": action,
        "reason": REASONS[action],
        "small": small,
        "ms": ms,
        "stock_crossed": option["stock_crossed"] if option else None,
        "stock_holds": option["stock_holds"] if option else None,
        "tight_holds": option["tight_holds"] if option else None,
        "rise_mm": rise,
        "intact": intact,
    }


def pack(cabinet, d, tracks):
    files = {
        **cabinet["common"],
        "decision.json": pretty(d),
        "readings.json": pretty(tracks),
    }
    if d["small"]:
        files.update(cabinet["change"])
    if d["ms"] is not None and d["action"] != "unchanged":
        branch = cabinet["small" if d["small"] else "large"][str(d["ms"])]
        prefix = "" if d["action"] == "patch" else "comparison/"
        files.update({prefix + k: v for k, v in branch["files"].items()})
    return files


def change(d, tracks):
    head = [
        "# " + d["frame"] + " · landing decision",
        "",
        "**Dry only. No authorized operation or physical result.**",
        "",
        d["reason"],
        "",
    ]
    for label in ("first", "retry"):
        if label not in tracks:
            continue
        r = tracks[label]
        event = r["nominal"]
        where = f"frame {event['frame']} · {event['frame'] / 8:.3f} s"
        t = event["ms"]
        nominal = f" · {t / 1000:.2f} s candidate" if t is not None else ""
        head += [
            f"## {label.capitalize()} film",
            "",
            f"{event['reason']} at {where}{nominal}.",
            f"{r['sensitive']} of {len(r['trials'])} tested placements change the action.",
        ]
        if r["recheck"]:
            head.append("Recheck " + " or ".join(" and ".join(group) for group in r["recheck"]) + ".")
        head.append("")
    if d["action"] == "patch":
        head += [
            f"Retain all 31 pieces and the 25 mm gap. Set both motors on 1A to level 6 at GO and brake at {d['ms'] / 1000:.2f} s in the dry comparison.",
            "Recheck passage on every restart. Do not copy this time to another run.",
            "",
        ]
    if d["small"]:
        head += ["Read WHEELS.md and revised/ASSEMBLY.md before any dry fit.", ""]
    if d["ms"] is not None:
        ms = d["ms"]
        head.extend(
            [
                f"Proposed simulation brake · {ms / 1000:.2f} s ({ms - 3050:+d} ms compared with 3.05 s).",
                f"Stock reference holds · {d['stock_holds']}/3.",
                "",
            ]
        )
    return "\n".join(head)


def make(home, frame, tracks, stock, rise, intact):
    require(set(tracks) in ({"first"}, {"first", "retry"}), "wrong observations")
    for k, r in tracks.items():
        require(not (k == "first" and r["small"]), "wrong starting wheels")
        expected = resolve(r["settings"], frame, r["small"], r["trials"])
        require(
            type(r["small"]) is bool
            and encode({**expected, "sha256": r["sha256"]}) == encode(r)
            and len(r["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in r["sha256"]),
            "changed trace",
        )
    ms = tracks.get("retry", {}).get("ms")
    selected = {(True, 3120)}
    if ms is not None:
        selected.add((tracks["retry"]["small"], ms))
    cabinet = bank(home / "cache", frame, stock, selected)
    d = decision(cabinet, frame, **tracks, rise=rise, intact=intact)
    files = pack(cabinet, d, tracks)
    files.update({"CHANGE.md": change(d, tracks), "counts.json": pretty(stock)})
    target = home / "packet"
    for name, v in files.items():
        p = target / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(v)
    save(target / "manifest.json", {"dry_only": True, "files": contents(target)})
    return d


def contents(p):
    return {str(q.relative_to(p)): sha(q) for q in p.rglob("*") if q.is_file() and q != p / "manifest.json"}


def match(path):
    require(path.is_file(), "choose the exact starting design.json")
    d = sha(path)
    names = [k for k, v in read(GATE).items() if v[str(INITIAL)]["judge"]["sha256"] == d]
    require(len(names) == 1, "expected a B88, D112 or SF104 3050 starting file")
    return names[0]


def run(
    dest,
    before,
    video,
    camera,
    retry=None,
    retry_cal=None,
    *,
    stock="upstream",
    rise=None,
    intact=False,
):
    require(not dest.exists() and not dest.is_symlink(), "choose a fresh output folder")
    require(
        (retry is None) == (retry_cal is None),
        "provide a new camera setup with the retry film",
    )
    frame = match(before)
    key = sha(before)
    tr = {"first": capture(video, camera, frame)}
    if retry:
        what = request(
            frame,
            tr["first"],
            rise,
            intact,
            frame in TWIN and task(stock)["inventory"].get("56145c01", 0) >= 4,
        )
        require(
            what in ("watch", "wheel"),
            "resolve the first decision before using a retry",
        )
        tr["retry"] = capture(retry, retry_cal, frame, what == "wheel")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        d = make(folder, frame, tr, stock, rise, intact)
        require(d["source_sha256"] == key == sha(before), "wrong starting file")
        shutil.copytree(folder / "packet", dest)
        require(contents(dest) == read(dest / "manifest.json")["files"], "copy changed")
    return d


def compare_decode(saved, decoded):
    """Keep file identity and every placement decision exact across colour decoders."""
    require(saved["sha256"] == decoded["sha256"], "recording bytes changed")

    def signature(r):
        return {
            **r,
            "trials": [{k: v for k, v in t.items() if k not in ("patches", "votes")} for t in r["trials"]],
        }

    require(
        encode(signature(saved)) == encode(signature(decoded)),
        "another decoder changed a trigger or placement decision. Recheck the recording, GO and camera marks",
    )
    peak = 0
    changed = 0
    count = 0
    for a, b in zip(saved["trials"], decoded["trials"], strict=True):
        for frame_a, frame_b in zip(a.get("patches", []), b.get("patches", []), strict=True):
            for u, v in zip(frame_a, frame_b, strict=True):
                for x, y in zip(u, v, strict=True):
                    count += 1
                    peak = max(peak, abs(x - y))
                    changed += int(x != y)
    if changed:
        print(
            "DECODE",
            changed,
            "of",
            count,
            "brightness samples differ, peak",
            peak,
            "· all trigger frames and actions agree",
        )
    return peak


def audit(path, video=None, retry=None):
    require(
        path.is_dir() and not path.is_symlink() and all(not f.is_symlink() for f in path.rglob("*")),
        "unexpected packet member",
    )
    d = read(path / "decision.json")
    tracks = read(path / "readings.json")
    stock = read(path / "counts.json")
    require(not retry or video, "supply the first film too")
    if video:
        require(bool(retry) == ("retry" in tracks), "supply every original film")
        for key, p in (("first", video), ("retry", retry)):
            if p:
                decoded = capture(p, tracks[key]["settings"], d["frame"], tracks[key]["small"])
                compare_decode(tracks[key], decoded)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        new = make(t, d["frame"], tracks, stock, d["rise_mm"], d["intact"])
        manifest = read(t / "packet" / "manifest.json")
        # Bind every byte, but allow a browser's JSON whitespace and number spelling.
        supplied = contents(path)
        require(
            read(path / "manifest.json") == {"dry_only": True, "files": supplied},
            "packet bytes or files changed",
        )
        require(
            encode(new) == encode(d) and set(supplied) == set(manifest["files"]), "changed decision or files"
        )
        for name, h in manifest["files"].items():
            if name in ("decision.json", "readings.json", "counts.json"):
                require(
                    encode(read(path / name)) == encode(read(t / "packet" / name)),
                    "changed recording or decision",
                )
            else:
                require(supplied[name] == h, "changed " + name)
    return d


def example(dest, name="pace", **kwargs):
    require(name in {"pace", "ask", "joint"}, "unknown example")
    first = "miss" if name == "joint" else "launch"
    frame = "D112" if name == "joint" else "B88"
    with tempfile.TemporaryDirectory() as tmp:
        _, source = large(frame, INITIAL, Path(tmp) / "source")
        inputs = [*demo_inputs(first)]
        if name == "pace":
            inputs += demo_inputs("watch")
        return run(dest, source, *inputs, **kwargs)


def demo_inputs(label):
    path = GATE.parent / f"passage-{label}-SIM.mp4"
    ref = read(GATE.parent / "passage-films.json")[label]
    require(sha(path) == ref["sha256"], "changed demo recording")
    camera = {key: ref["calibration"][key] for key in ("a", "b")}
    return [path, dict(camera, go_frame=0, error_px=1)]


def export(folder, path):
    from checks.motion.distribution import archive, unpack

    path.parent.mkdir(parents=True, exist_ok=True)
    data = {k: (folder / k).read_bytes() for k in (*contents(folder), "manifest.json")}
    archive(path, data)
    require(unpack(path) == data, "changed archive")


def command(a):
    if a.command == "check-passage":
        folder = a.folder
        d = audit(folder, a.video, a.retry_video)
        if not a.video:
            print("Replayed saved pixels. Supply the original films to recheck the video bytes.")
    else:
        folder = a.out
        if a.zip:
            require(
                not a.zip.exists()
                and not a.zip.is_symlink()
                and not a.zip.resolve().is_relative_to(folder.resolve()),
                "choose a new ZIP path outside the packet",
            )
        stock = read(a.inventory) if a.inventory else "upstream"
        if isinstance(stock, dict) and "inventory" in stock:
            stock = stock["inventory"]
        kw = {"stock": stock, "rise": a.rise_mm, "intact": a.intact}
        if a.example:
            require(
                not any((a.video, a.camera, a.retry_video, a.retry_camera)),
                "an example already has its own inputs",
            )
            d = example(folder, a.example, **kw)
            print("SIMULATED example")
        else:
            require(
                a.video and a.camera,
                "supply --video and --camera for the first recording",
            )
            d = run(
                folder,
                a.design,
                a.video,
                read(a.camera),
                a.retry_video,
                read(a.retry_camera) if a.retry_camera else None,
                **kw,
            )
            print("LOCAL video · origin unverified")
        if a.zip:
            export(folder, a.zip)
    print(d["frame"], d["action"].upper(), "· dry only")
    for label, r in read(folder / "readings.json").items():
        print(
            label,
            r["nominal"]["reason"],
            "frame",
            r["nominal"]["frame"],
            "· candidate",
            r["nominal"]["ms"],
            "ms ·",
            r["sensitive"],
            "of",
            len(r["trials"]),
            "changes",
        )
        if r["recheck"]:
            print("Recheck", " or ".join(" and ".join(group) for group in r["recheck"]))
    print(d["reason"])
    if d["action"] == "patch":
        print(f"All 31 pieces stay. GO level 6, brake 3.05 → {d['ms'] / 1000:.2f} s on 1A. Gap 25 mm.")
    print(folder / "CHANGE.md")
