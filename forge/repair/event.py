"""Rebuild an isolated offline braking kit. All branches are dry and reference checked."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from forge.assembly import sequence
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, digest, read, require, save, sha
from forge.judge import check_binding
from forge.package import inventory, table, wire_text
from forge.repair.chassis import HERE
from forge.repair.delta import hardware
from forge.repair.kit import construct, task
from forge.repair.latch import observe
from forge.repair.video import CALIBRATION
from forge.tracker import red_track

BASE = "pair-96-8x24-d2"
SLOTS = (2850, 2900, 3000, 3150, 3250, 3400, 3500, 3650, 3750, 3900, 4000, 4050)
SAMPLES = {
    "deck02": ("reduced", "deck02/283"),
    "deck07": ("reduced", "deck07/283"),
    "nominal": ("full", "nominal"),
    "faster": ("full", "fast_offset"),
}
SENSOR = ROOT / "forge/repair/latch.py"
PLAYER = ROOT / "forge/repair/preview.py"


def clips():
    bank = read(HERE / "brake-picks.json")
    samples = {
        **SAMPLES,
        "timeout": (
            "reduced",
            next(k for k, v in sorted(bank["reduced"].items()) if v["reason"] == "timeout"),
        ),
    }
    return {k: bank[pop][name]["prefix"] for k, (pop, name) in samples.items()}


def replay(samples):
    # Stop consuming the input as soon as the event is latched.
    seen = []

    def feed():
        for point in samples:
            seen.append(point)
            yield point

    event = observe(feed())
    require(event["brake_ms"] is None or event["brake_ms"] in SLOTS, "no qualifying schedule")
    return {"event": event, "x_5mm": seen, "sample_hz": 8, "physical_pass": None, "dry_only": True}


def read_clip(video, config):
    from forge.repair.video import sample

    require(
        type(config) is dict
        and set(config) == {"camera", "marker", "first", "gap_mm"}
        and config["marker"] == "axle_midpoint"
        and config["first"] == BASE
        and config["gap_mm"] == 25,
        "use the midpoint of the axles, a 25 mm gap and the d2 file",
    )
    cal = config["camera"]
    require(type(cal) is dict and set(cal) == set(CALIBRATION), "missing camera calibration")
    sample([], cal)  # applies the same bounds before opening the video
    key = sha(video)
    trace = red_track(video)
    require(sha(video) == key, "video changed")
    sign = 1 if cal["direction"] == "right" else -1
    pts = trace[round(cal["go_s"] * 8) :]
    values = (
        None if p is None else round((p[0] - 320 * cal["origin_fraction"]) * 200 * sign / cal["pixels_per_m"])
        for p in pts
    )
    return {**replay(values), "setup": config, "origin": "local video, unverified", "video_sha256": key}


def check_proof(token, path, proof):
    check_binding(proof, path, "ramp", 1)
    require(
        proof["passed"] and proof["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"),
        "reference failed",
    )
    r = read(path)
    require(
        r["motor_program"]
        == [{"t": 0, "motor": "all", "level": 6}, {"t": int(token) / 1000, "motor": "all", "level": "brake"}]
        and r["start_gap_mm"] == 25,
        "command drift",
    )


def guide(design, steps, access, schedule, *, label="Ridge 96"):
    places = {p["name"]: p for p in design["parts"]}
    hubs = [places[key]["pos_mm"] for key in ("wheel_fr", "wheel_rr")]
    midpoint = tuple((a + b) / 2 for a, b in zip(*hubs, strict=True))
    require(midpoint[2] == 31.32, "this camera guide requires large wheels")
    approach = {r["part"]: r["from"] for r in access["placements"]}
    text = [
        f"# {label} · Camera brake",
        "",
        "**Dry fit only.** The gap is 25 mm. No print is required. Check inventory.csv first.",
        "Keep power isolated. X is forward, Y points left and Z up. Positions are model origins in mm. A stud pitch is 8 mm.",
        "",
        access["scope"],
        "",
    ]
    for step in steps:
        text.extend(
            [
                f"## {step['number']}. {step['title']}",
                "",
                step["action"],
                "",
                "| Part | ID | From | X | Y | Z | Yaw |",
                "|---|---|---|---:|---:|---:|---:|",
            ]
        )
        for k in step["parts"]:
            p = places[k]
            text.append(
                "| "
                + " | ".join(map(str, [k, p["part"], approach[k], *p["pos_mm"], p.get("yaw_deg", 0)]))
                + " |"
            )
        text.extend(["", "Check · " + step["check"], ""])
    text += [
        "## Wiring",
        "",
        *wire_text(schedule),
        "",
        "## Mark the axle midpoint",
        "",
        (
            "For a future controlled camera test, mark the midpoint between the two axle centres on the visible side, "
            f"level with their line. In the level model this is X = {midpoint[0]:g} and Z = {midpoint[2]:g} mm. Use the marker plane for the ruler. "
            "Do not reuse a centre-of-mass calibration. A real marker and its mass, clearance and retention remain unverified."
        ),
        "",
    ]
    return "\n".join(text)


README = """# Camera brake · dry evaluator

**No hardware control.** One 29-piece d2 robot, a 25 mm gap and no replacement.
Read ASSEMBLY.md and TEST.md. This is an extra camera observation on the retry.
A single failed clip cannot tell you which time will be right on the next run.

Use Python 3.12 in this folder. No dependencies, robot or network are needed.

```sh
python3 control.py --example deck02
python3 control.py --example deck07
python3 control.py --example nominal
python3 control.py --example faster
python3 control.py --example timeout
```

The examples contain horizontal samples from a simulated retry up to the
decision. The preview reads them in order, latches once and prints the
commands for the selected file. It has no serial driver. For a different
recording use `python -m forge brake --video … --setup examples/axle-camera.json
--out out/Braking` from the repository. For premeasured samples use
`python3 control.py --samples track.jsonl` here. Supply one object on each
line, starting with `{"frame":0,"x_5mm":-21}`. The position is measured in
5 mm steps. A missing measurement is null. Never fill a missing frame.

Both motors drive at level 6 from GO. Read the **axle midpoint** marker every
125 ms. At the first sample at or above 470 mm, allow another 125 ms for
processing. Round up to the next 50 ms slot, earliest 2.85 s. A deadline
of 4.05 s applies if the marker has not crossed by 3.875 s. A missing or
ambiguous marker invalidates the preview. A timeout is a stop condition.

Each branches subfolder contains the exact design, motor schedule and original
three-run Ramp 1 evidence for one possible time. Do not preselect a fixed time
from these examples. The upstream crossing check does not test live feedback
or prove a five-second hold. The selected time depends on motion during the
retry. Never operate the robot from a recorded trace.
"""

TEST = """# Remaining tests

1. Verify the supplied parts, retention, clearances and unpowered wheel
   rotation. Verify the two motor signs and terminal brake on paper.
2. Use a mock bridge and isolated test stand to measure exposure, decoding,
   computation, message refresh, receiver delay and actual brake response.
   Check startup and all lost-frame, lost-link and brownout modes.
   The simulated delay allowance is unverified. This kit contains no
   live control or independent emergency stop.
3. Before any future controlled trial, obtain separate approval for the
   rig, containment and test operator. Include a physical disconnect and
   catch barrier. Check the fixed camera, visible scale, GO synchronization,
   marker visibility through pitch and independent observation of all wheels.
4. Pre-register randomized matched timer and extra-camera trials. Preserve
   first failures and count the extra camera cost, all interventions and
   missed triggers. Record full robot support, remaining edge distance,
   stability for five seconds and repeated outcomes. The model checks use
   different support proxies and cannot adjudicate the real robot.
"""


def existing():
    r = read(HERE / "brake-picks.json")
    require(r["source"] == sha(SENSOR), "event rule changed")
    return r


def generate(dest, inventory_counts="upstream", observation=None):
    stock = task(inventory_counts)
    proof = existing()
    folder = dest / "branches"
    for ms in SLOTS:
        t = str(ms)
        branch = folder / t
        _, path = construct(BASE + "@" + t, branch)
        v = proof["qualifications"][t]
        check_proof(t, path, v)
        r = inspect(path, stock)
        require(r["ok"] and not r["warnings"], "missing parts or invalid program")
        save(branch / "reference.json", v)
        save(branch / "program.json", r["schedule"])
        if ms == SLOTS[0]:
            d = read(path)
            steps = sequence(d, "pair", r)
            access = screen(path, steps)
            access.pop("design_sha256")
            save(dest / "assembly.json", steps)
            save(dest / "paths.json", {"hardware_sha256": digest(hardware(d)), **access})
            table(dest / "inventory.csv", inventory(r, stock))
            (dest / "ASSEMBLY.md").write_text(guide(d, steps, access, r["schedule"]))
    for name, samples in clips().items():
        save(
            dest / "examples" / (name + ".json"),
            {"x_5mm": samples, "units_mm": 5, "hz": 8, "source": "synthetic hub motion"},
        )
    if observation is not None:
        save(dest / "observation.json", observation)
        (dest / "track.jsonl").write_text(
            "".join(json.dumps({"frame": i, "x_5mm": x}) + "\n" for i, x in enumerate(observation["x_5mm"]))
        )
    (dest / "README.md").write_text(README)
    (dest / "TEST.md").write_text(TEST)
    shutil.copyfile(SENSOR, dest / "latch.py")
    shutil.copyfile(PLAYER, dest / "control.py")
    for name in ("NOTICE.md", "LICENSE", "LICENSE-DATA", "LICENSE-BSD"):
        shutil.copyfile(ROOT / name, dest / name)
    meta = {
        "format": "camera-brake-1",
        "dry_only": True,
        "physical_pass": None,
        "inventory": inventory_counts,
        "first": BASE,
        "source_sha256": proof["initial"],
        "branches_ms": list(SLOTS),
        "files": {p.relative_to(dest).as_posix(): sha(p) for p in sorted(dest.rglob("*")) if p.is_file()},
    }
    save(dest / "manifest.json", meta)


def verify(folder):
    r = read(folder / "manifest.json")
    require(
        r["dry_only"] is True
        and r["physical_pass"] is None
        and not any(p.is_symlink() for p in folder.rglob("*")),
        "invalid dry package",
    )
    files = {
        p.relative_to(folder).as_posix(): sha(p)
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p != folder / "manifest.json" and "__pycache__" not in p.parts
    }
    require(
        files == r["files"]
        and sha(folder / "control.py") == sha(PLAYER)
        and sha(folder / "latch.py") == sha(SENSOR),
        "changed program or files",
    )
    observed = read(folder / "observation.json") if "observation.json" in files else None
    if observed is not None:
        require(
            replay(iter(observed["x_5mm"]))["event"] == observed["event"]
            and observed["physical_pass"] is None,
            "changed measurement",
        )
    with tempfile.TemporaryDirectory() as tmp:
        replica = Path(tmp) / "dry"
        generate(replica, r["inventory"], observed)
        require(
            read(replica / "manifest.json") == r,
            "package does not match the original input and reference checks",
        )
    for name, s in clips().items():
        output = subprocess.run(
            [sys.executable, "-B", "-E", str(folder / "control.py"), "--example", name],
            text=True,
            capture_output=True,
            timeout=60,
            check=False,
        )
        require(
            output.returncode == 0
            and "No device opened" in output.stdout
            and f"{observe(s)['brake_ms']} ms" in output.stdout,
            "incorrect dry playback",
        )
    return r


def build(dest, archive=None, stock="upstream", observation=None):
    require(not dest.exists() and not dest.is_symlink(), "use a new directory")
    if archive:
        require(
            not archive.exists() and not archive.resolve().is_relative_to(dest.resolve()),
            "choose a fresh external ZIP path",
        )
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "desk"
        generate(stage, stock, observation)
        r = verify(stage)
        shutil.copytree(stage, dest)
        require(all(sha(dest / k) == h for k, h in r["files"].items()), "damaged package copy")
    if archive:
        archive.parent.mkdir(exist_ok=True, parents=True)
        with ZipFile(archive, "x") as z:
            for name in sorted([*r["files"], "manifest.json"]):
                t = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                t.external_attr = 0o100644 << 16
                z.writestr(t, (dest / name).read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
        with ZipFile(archive) as z:
            require(
                z.testzip() is None
                and all(z.read(k) == (dest / k).read_bytes() for k in [*r["files"], "manifest.json"]),
                "archive failed verification",
            )
    return r
