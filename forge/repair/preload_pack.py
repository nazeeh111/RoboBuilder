"""A reproducible local camera and five stock-screened timing branches per staggered drive."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from checks.motion.preload_gate import (
    AXLES,
    BASE,
    GATE,
    approved,
    drawing,
    machine,
    verify,
)
from forge import viewer_export
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, read, require, save, sha
from forge.package import courses, inventory, table
from forge.repair.delta import apply, operations
from forge.repair.kit import task
from forge.repair.passage_pack import NOTICE, assembly, contents
from forge.repair.preload import ERROR_PX, eligible

TEST = """# Independent checks before any bench trial

This kit is for **unpowered assembly and software replay only**. No live
transmitter, port, driver, authorization or physical result is included.
The installed brake in this experiment is an event in the simulator.
It is not a physical failsafe. Do not use the camera to prevent a fall.

1. With power removed check the inventory including already installed
   parts. Verify every pin, the centre of the two riser plates, cable
   freedom and receiver. Inspect both motor joints and axle retention.
   Hand-turn all wheels. Stop at binding, loose mounts, asymmetry or
   clearance doubt. Check the actual rubber footprint with load.
2. Open viewer.html locally. Compare the two motor axes and the two axle
   positions with ASSEMBLY.md. Inspect the gears using the insertion
   slider. Its collision boxes do not account for deformation or tools.
3. Run python3 control.py --dry-run to check every saved file. Compare the
   GO and brake events in programs/3050/program.json with the manual.
   Every earlier time is a complete, independently screened file with
   its own receiver schedule. The 25 mm gap, hardware and drive levels
   never change. Reject the packet if the source or a single file differs.
4. Record observations with a fixed perpendicular camera, the scene lit
   evenly and both landing ends visible. Retain the operator-set GO and
   unedited footage. Never infer arrival from a manually trimmed ending.
   Check that the landing is clear in the initial image. Test changes in
   illumination, empty films and partial views offline. Keep invalid
   decisions in the record. A passing image test is not a stopping test.
5. Only a qualified operator on an authorized enclosed rig could evaluate
   power, grip, delay or transfer. First verify independent power removal,
   containment, signal-loss behavior and actual delivery time on a stand.
   Confirm a hardware brake can be scheduled and retained through camera
   loss. Allow for capture, software, transmitter and motor delay. A
   125 ms computation allowance was assumed in simulation.
6. Pre-register separate builds and courses. Randomize matched trials of
   repeat, direct video correction, a single camera line and all placements.
   Charge every trial and every rebuild. Preserve battery, surface,
   dimensions, commands sent and received, and any intervention. Have a
   separate observer verify the whole robot is upright and supported for
   five seconds, motionless in the final second, with no outside assistance.
   Score ordinary crossings, failed stops and damage separately.
"""


def start_text(frame, times, coords):
    f, r = coords
    seconds = ", ".join(f"{t / 1000:.2f}" for t in times[:-1])
    return f"""# {frame} · keep the chassis and preload the brake

**Dry only.** Use viewer.html to inspect the 31 stock pieces and follow
the nine steps. No print is needed. Read TEST.md before any bench work.

Keep the 25 mm gap, two L motors on receiver 1A and level 6 from GO.
Axle centres are X = {f} and {r} mm. Do not exchange wheels or move
either axle. Leave the 3.05 s brake installed in the simulator. The
only possible edits bring it forward to {seconds} s.

## Inspect a failed run

Run §python3 control.py --dry-run§ from this folder. To check another
source add §--design path/to/design.json§. Byte identity is intentional.
On a fixed bright view, mark A at the start of the level landing and B
at its end 352 mm away, in the plane of the near wheels. Leftward
travel is supported. Read points in a 320 × 180 view. Use the first
sample at GO and provide at least 3.125 seconds after it. Set GO in
units of one eighth of a second from the beginning of the MP4.

§§§sh
python3 control.py --dry-run --first --video start.mp4 --go-frame 0 --points AX AY BX BY
python3 control.py --dry-run --video retry.mp4 --go-frame 0 --points AX AY BX BY
§§§

Replace AX AY BX BY with four measured numbers. The second recording
needs its own points if the camera moved. Install FFmpeg or
imageio-ffmpeg to read a file. Alternatively replace the video and GO
arguments with §--rgb§ and pipe 320 × 180 RGB24 frames at 8 Hz starting
at GO. That mode reads one frame at a time and closes on a decision.
Use §--json§ for a machine-readable dry response.

The repair desk also exports a decision file. Run
§python3 control.py --dry-run --record reading.json§ to replay the saved
samples. Add §--verify-first start.mp4§ and, for two observations,
§--verify-retry retry.mp4§ to verify the exact file hashes and the
events from a second decoder. If the results disagree, stop and review
the image and GO. A saved camera record is not a physical verdict.

## What changes

A first film can tell you to check the mount or monitor the restart.
It cannot predict the next speed. The restart reader asks whether
every covered placement of the three strips saw the tyre approach and
cross. The range covers horizontal errors on A and B and a height
error up to {ERROR_PX} pixels. Some extra placements are checked too.
The controller chooses the earliest screened time at least one frame
after confirmation. It can never add drive time. If a valid arrival
is missing or too late, the simulation keeps the existing timer.
A dark patch or moving shadow can still fool the reader. Stop if
camera alignment, part condition or the reference plane is uncertain.

Look in programs/ for the exact motor programs, patch operations and
stock crossing and stopping checks. They apply to the reference ramp.
This kit contains no trial grades from the new slopes and no claim
that the proposed time succeeded in the recording or on hardware.
""".replace("§", chr(96))


def populate(home, frame, stock="upstream", *, viewer=True):
    from forge.repair import approach_kit

    req = task(stock)
    extended = frame in approach_kit.FRAMES
    if extended:
        gate, allowed, centers = approach_kit.qualified(frame)
        make = approach_kit.machine
    else:
        require(frame in AXLES, "choose P88, P96, V88 or V96")
        gate = read(GATE)
        verify(gate, full=False)
        allowed, centers = approved(gate, frame), AXLES[frame]

        def make(name, ms, folder):
            return machine(name, ms, folder)[1]

    times = eligible(allowed)
    home.mkdir(parents=True, exist_ok=False)
    before = home / "design.json"
    path = make(frame, BASE, home)
    d = read(path)
    info = inspect(path, req)
    require(
        info["ok"] and not info["warnings"] and sum(info["bom"].values()) == 31, "check part counts and fit"
    )
    steps = (approach_kit.steps if extended else drawing)(frame, path, info)
    access = screen(path, steps)
    require(len(access["placements"]) == 31, "incomplete installation")
    items = inventory(info, req)
    info["insertion"] = access
    table(home / "inventory.csv", items)
    save(home / "counts.json", stock)
    save(home / "assembly.json", steps)
    save(home / "paths.json", access)
    save(home / "program.json", info["schedule"])
    (home / "ASSEMBLY.md").write_text(assembly(frame, d, steps, access, info["schedule"]))
    (home / "TEST.md").write_text(TEST)
    if extended:
        approach_kit.relocation(home, frame)
    (home / "START.md").write_text((approach_kit.start if extended else start_text)(frame, times, centers))
    for f in NOTICE:
        shutil.copyfile(ROOT / f, home / f)
    for src, dest in [
        ("preload_player.py", "control.py"),
        ("preload.py", "preload.py"),
        ("beam.py", "beam.py"),
    ]:
        shutil.copyfile(Path(__file__).with_name(src), home / dest)
    for ms in times:
        folder = home / "programs" / str(ms)
        path = make(frame, ms, folder)
        target = read(path)
        check = inspect(path, req)
        require(
            check["ok"]
            and not check["warnings"]
            and info["bom"] == check["bom"]
            and target == {**d, "motor_program": target["motor_program"]},
            "unexpected hardware change",
        )
        ref = gate[frame][str(ms)]
        require(sha(path) == ref["judge"]["sha256"], "wrong stock design")
        save(folder / "program.json", check["schedule"])
        save(folder / "reference.json", ref)
        if ms != BASE:
            from forge.io import digest

            change = {
                "operations": list(operations(d, target)),
                "source_sha256": sha(before),
                "target_sha256": sha(path),
                "target_digest": digest(target),
            }
            require(apply(before, change) == target, "unusable motor edit")
            save(folder / "patch.json", change)
    course = courses.task("ramp", 1)
    meta = {
        "title": frame + " · preloaded brake",
        "frame": frame,
        "span_mm": centers[0] - centers[1],
        "design_sha256": sha(before),
        "stock_sha256": info["stock_digest"],
        "eligible_ms": list(times),
        "state": "Unpowered inspection only",
        "task": course["id"],
        "variant": frame,
        "dry_only": True,
        "official_pass": True,
        "physical_pass": None,
        "print_required": False,
        "viewer": viewer,
    }
    if viewer:
        (home / "viewer.html").write_text(
            viewer_export.html(
                meta, before, items, steps, info, gate[frame][str(BASE)]["judge"], None, course, None
            )
        )
        shutil.copyfile(viewer_export.VIEWER / "fonts/OFL.txt", home / "OFL.txt")
    save(home / "manifest.json", {**meta, "files": contents(home)})
    return meta


def build(dest, frame, inventory="upstream", archive=None):
    require(not dest.exists() and not dest.is_symlink(), "choose a new output")
    if archive:
        require(
            not archive.exists()
            and not archive.is_symlink()
            and not archive.resolve().is_relative_to(dest.resolve()),
            "choose a new ZIP outside the packet",
        )
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "kit"
        meta = populate(work, frame, inventory)
        shutil.copytree(work, dest)
    fail_if_changed(dest)
    if archive:
        from forge.repair.passage_pack import export

        export(dest, archive)
    return meta


def fail_if_changed(home):
    require(
        home.is_dir() and not home.is_symlink() and all(not p.is_symlink() for p in home.rglob("*")),
        "unexpected link",
    )
    m = read(home / "manifest.json")
    require(m["files"] == contents(home), "packet changed")
    return m


def audit(home):
    m = fail_if_changed(home)
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "packet"
        populate(target, m["frame"], read(home / "counts.json"))
        require(read(target / "manifest.json") == m, "generated files or source differ")
    # Execute the project's checked player only after reproducing the complete packet.
    p = subprocess.run(
        [
            sys.executable,
            "-ISB",
            "-c",
            "import runpy,sys; sys.path.insert(0,'.'); runpy.run_path('control.py',run_name='__main__')",
            "--dry-run",
            "--json",
        ],
        cwd=home,
        capture_output=True,
        check=False,
        text=True,
        timeout=45,
    )
    require(
        p.returncode == 0
        and json.loads(p.stdout)
        == {
            "frame": m["frame"],
            "dry_only": True,
            "physical_pass": None,
            "observation": None,
            "program_ms": None,
        },
        "dry check failed",
    )
    return m


def cli(a):
    if a.command == "preload":
        stock = read(a.inventory) if a.inventory else "upstream"
        if isinstance(stock, dict) and "inventory" in stock:
            stock = stock["inventory"]
        folder = a.out
        m = build(folder, a.frame, stock, a.zip)
    else:
        folder = a.folder
        m = audit(folder)
    print(m["frame"], "· 31 parts · dry only · screened brake times", m["eligible_ms"], "ms")
    print(folder / "START.md")
