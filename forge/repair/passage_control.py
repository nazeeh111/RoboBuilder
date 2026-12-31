"""Read only a dry decision directory. No device driver, network interface or port access."""

import argparse
import hashlib
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dry-run", action="store_true", required=True)
    p.parse_args()
    folder = Path(__file__).resolve().parent

    def get(name):
        return json.loads((folder / name).read_text())

    result = get("decision.json")
    if result.get("dry_only") is not True or result.get("physical_pass") is not None:
        raise SystemExit("Not a dry comparison")
    print("DRY ONLY", result["action"], result["frame"])
    print(result["reason"])
    if result["action"] != "patch":
        print("No qualified timing patch issued. Keep power disconnected.")
        return
    before = (folder / "before.json").read_bytes()
    proposed = (folder / "design.json").read_bytes()
    if any(
        hashlib.sha256(b).hexdigest() != result[k]
        for b, k in ((before, "source_sha256"), (proposed, "target_sha256"))
    ):
        raise SystemExit("Design changed")
    command = json.loads(proposed)["motor_program"]
    ms = result["ms"]
    program = get("program.json")
    signals = program["ir"]
    if (
        not result["stock_crossed"]
        or result["stock_holds"] != 3
        or result["small"]
        or command
        != [
            {"motor": "all", "level": 6, "t": 0},
            {"motor": "all", "level": "brake", "t": ms / 1000},
        ]
        or len(signals) != 2
        or [r["t"] for r in signals] != [0, ms / 1000]
        or [r["ch"] for r in signals] != [1, 1]
        or [r["A"] for r in signals] != ["6", "brake"]
        or any(r["B"] != "0" for r in signals)
        or len(program["motors"]) != 2
        or any(m["channel"] != 1 or signals[1][m["output"]] != "brake" for m in program["motors"])
    ):
        raise SystemExit("Check the dry program and stop reference")
    for row in signals:
        print(f"{row['t']:.3f} s   channel {row['ch']}   A {row['A']}   B {row['B']}")
    print("No hardware command sent. This observation is specific to its own restart.")


if __name__ == "__main__":
    main()
