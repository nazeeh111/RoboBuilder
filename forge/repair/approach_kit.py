"""Derive the two asymmetric positions and a reversible one-stud comparison from checked files."""

from __future__ import annotations

import tempfile
from pathlib import Path

from checks.motion.approach_gate import (
    BASE,
    FRAMES,
    GATE,
    machine,
    menu,
    validate,
    verify,
)
from forge.assembly import sequence
from forge.io import read, require, save, sha
from forge.repair.bare_frame import robot


def qualified(frame):
    gate = read(GATE)
    verify(gate)
    return gate, menu(gate, frame), FRAMES[frame]


def steps(frame, path, info):
    front, rear = FRAMES[frame]
    # Sequence supplies only common component names and the unchanged upper stack.
    # Verify all coordinates before assigning the actual holes and access paths.
    with tempfile.TemporaryDirectory() as tmp:
        check = validate(frame, BASE, Path(tmp) / "current")
        require(sha(path) == sha(check), "different drive positions")
        _, base = robot("B88", BASE, Path(tmp) / "template")
        order = sequence(read(base), "pair", info)
    a, b = (64 - front) // 8, (64 + rear) // 8
    order[0]["action"] = (
        f"Keep the battery disconnected and the deck centred at X = 0. Place the front L motor at X = {front - 16} mm "
        f"and rear motor at X = {rear + 16} mm, both sockets toward negative Y on the right."
    )
    order[2]["action"] = (
        "Use two 1×16 beams (3703), studs up, row_f on the right. Count holes inward from each end. "
        f"Front axle hole {a}, pins {a + 1} and {a + 3}, motor socket {a + 2}. "
        f"Rear axle hole {b}, pins {b + 1} and {b + 3}, motor socket {b + 2}."
    )
    order[3]["action"] = (
        f"Feed the pinion shafts through the right beam, hole {a + 2} from the front and {b + 2} from the rear. "
        "Seat the pinions 8.2 mm outboard of its centreline."
    )
    order[4]["action"] = (
        f"Feed the long axles from the left through hole {a} from the front at X = {front} mm and hole {b} "
        f"from the rear at X = {rear} mm. Centre both shafts at Y = −8 mm. Align each 24-tooth gear with "
        "its pinion on the right."
    )
    return order


def relocation(home, frame):
    other = next(k for k in FRAMES if k != frame)
    into = read(home / "design.json")
    with tempfile.TemporaryDirectory() as tmp:
        path = machine(other, BASE, Path(tmp))
        before, identity = read(path), sha(path)
    require(
        all(before[k] == into[k] for k in before if k not in ("name", "description", "parts")),
        "other interface or schedule",
    )
    prior = {p["name"]: p for p in before["parts"]}
    shift = FRAMES[frame][0] - FRAMES[other][0]
    moves = []
    for p in into["parts"]:
        key = p["name"]
        old = prior[key]
        if p == old:
            continue
        x, y, z = old["pos_mm"]
        require({**old, "pos_mm": [x + shift, y, z]} == p, "unexpected non-rigid edit")
        moves.append({"part": key, "id": p["part"], "from_x_mm": x, "to_x_mm": x + shift})
    require(
        len(before["parts"]) == len(into["parts"]) == 31 and len(moves) == 11 and abs(shift) == 8,
        "wrong relocation",
    )
    save(
        home / "relocation.json",
        {
            "source": other,
            "target": frame,
            "source_sha256": identity,
            "target_sha256": sha(home / "design.json"),
            "retained": 31,
            "pick": [],
            "return": [],
            "new_prints": 0,
            "changes": moves,
            "powered": False,
            "physical_pass": None,
        },
    )
    a = (64 - FRAMES[frame][0]) // 8
    (home / "MOVE.md").write_text(f"""# Comparing {other} with {frame}

**Only for an unpowered comparison.** This applies to the exact {other}
3.05 s file named by the source hash in relocation.json. It is not a
claim that moving the motor will fix your run. If starting with loose
pieces use ASSEMBLY.md instead. The video does not identify a broken
joint. Stop and inspect any damage first.

1. Photograph the cable paths. Isolate power. Work back through the
   upper assembly, removing the receiver, battery, deck and loose
   risers. Retain all 31 pieces. Keep the rear group in its original holes.
2. Support both beams. Remove the front wheels, remove the front gear
   and slide its axle out to the left. Remove the pinion and short shaft
   on the right. Release the front pins without bending the beams.
3. Move the **entire front group one stud {"forward" if shift > 0 else "back"}**.
   Its 11 entries in relocation.json all move by {shift:+d} mm in X.
   Count inward from the front. Use hole {a} for the axle, holes {a + 1}
   and {a + 3} for the pins and hole {a + 2} for the motor socket.
   Keep the rear axle in hole 1 from the rear at X = −56 mm.
4. Use steps 3–6 of the {frame} sequence to seat the shafts, gears and
   wheels. Rebuild the upper stack from the guide. Inspect both front
   spacer joints, gear mesh, wire slack, free rotation and axle retention.
   Stop if any part binds. Check the receiver mapping with power isolated.
5. Restore the 25 mm leading-edge gap in the model. No change is made
   to the original 3.05 s command. Use the destination camera spacing.
   An insertion sweep verifies the full destination sequence. Removal
   forces and access while partially assembled have no such proof.
   If access is blocked, disassemble fully and follow the complete guide.

No new parts, discarded pieces or printing. The opposite kit gives the
reverse move. Keep the two experimental outcomes separate.
""")


def start(frame, times, coords):
    f, r = coords
    return f"""# {frame} · inspect the landing before changing hardware

Keep power disconnected. Use viewer.html for the printable nine steps
and inventory.csv to check all 31 stock pieces. No printing is required.
The axles are at X = {f} and {r} mm. Use the original 25 mm start gap,
two L motors on 1A at level 6 and the 3.05 s brake in simulation.
See TEST.md. MOVE.md only describes the one-stud comparison from the
other exact layout. No evidence from a later trial is in this kit.

Run §python3 control.py --dry-run§ without connecting hardware.
For the failed recording and a separately observed retry, mark the
start and end of the 352 mm level landing in the near-wheel plane.
Use the 320 × 180 view at 8 Hz. AX AY BX BY are pixel coordinates.
GO is the frame number of the launch. Confirm it on each recording.
The player needs FFmpeg or imageio-ffmpeg for video.

§§§sh
python3 control.py --dry-run --first --video start.mp4 --go-frame GO --points AX AY BX BY
python3 control.py --dry-run --video retry.mp4 --go-frame GO --points AX AY BX BY
§§§

The original program stays installed in the simulation until a
confirmed earlier request. Only {", ".join(f"{t / 1000:.2f}" for t in times)}
seconds have a complete program here. Each file passed the three stock
crossing and three stop checks. No evidence of physical success follows.

If all strip positions detect arrival by frame 18 on the retry, the
builder withholds the patch. The earlier research command lacks stock
qualification. Do not substitute the next time. Measure GO and actual
motor response together, verify the drawing and inspect the front
spacer joints. There is no live control or instruction to power a robot.
""".replace("§", chr(96))
