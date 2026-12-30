"""Dry preview for the 96 mm d2 axle marker. Includes no serial or network driver."""

import argparse
import hashlib
import json
from pathlib import Path

if __package__:
    from .latch import BrakeLatch
else:
    from latch import BrakeLatch

ROOT = Path(__file__).resolve().parent


def checked(name, expected):
    p = ROOT / name
    if (
        not p.resolve().is_relative_to(ROOT)
        or p.is_symlink()
        or hashlib.sha256(p.read_bytes()).hexdigest() != expected
    ):
        raise ValueError("Changed file " + str(name))
    return json.loads(p.read_text())


def frames(p):
    with p.open("rt", encoding="utf8") as f:
        for row in f:
            item = json.loads(row)
            if not isinstance(item, dict) or set(item) != {"frame", "x_5mm"}:
                raise ValueError("Expected frame and x_5mm only.")
            yield item["frame"], item["x_5mm"]


def main():
    a = argparse.ArgumentParser(description=__doc__)
    src = a.add_mutually_exclusive_group(required=True)
    src.add_argument("--example", choices=("deck02", "deck07", "nominal", "faster", "timeout"))
    src.add_argument("--samples", type=Path, help="One JSON object per line, from frame zero, 8 Hz")
    args = a.parse_args()
    state = json.loads((ROOT / "manifest.json").read_text())
    if state["dry_only"] is not True or state["physical_pass"] is not None:
        raise ValueError("Invalid kit")
    if args.samples:
        samples = frames(args.samples)
    else:
        fixture = "examples/" + args.example + ".json"
        samples = enumerate(checked(fixture, state["files"][fixture])["x_5mm"])
    gate = BrakeLatch()
    event = None
    for i, x in samples:
        if type(i) is not int or i != gate.count:
            raise ValueError("Missing or duplicate sample at frame " + str(gate.count))
        event = gate.push(x)
        if event:
            break
    print("Dry preview only. No device opened.")
    if not event or event["brake_ms"] is None:
        raise SystemExit("STOP. Missing or invalid marker evidence. No schedule emitted.")
    slot = str(event["brake_ms"])
    target = "branches/" + slot + "/"
    plan = checked(target + "program.json", state["files"][target + "program.json"])
    design = checked(target + "design.json", state["files"][target + "design.json"])
    proof = checked(target + "reference.json", state["files"][target + "reference.json"])
    if (
        proof["sha256"] != state["files"][target + "design.json"]
        or not proof["passed"]
        or len(design["motor_program"]) != 2
        or design["motor_program"][0]["level"] != 6
        or plan["ir"][-1]["t"] * 1000 != int(slot)
        or plan["ir"][-1]["A"] != "brake"
    ):
        raise ValueError("Different program")
    print("Frame", event["frame"], event["reason"], "→", slot, "ms")
    for e in plan["ir"]:
        print(f"{e['t']:.2f} s   C {e['ch']} {e['A']} {e['B']}")
    if event["reason"] == "timeout":
        print("STOP. No crossing by the deadline. Do not infer a hold.")
    print("The crossing and stopping outcome must be recorded separately.")


if __name__ == "__main__":
    main()
