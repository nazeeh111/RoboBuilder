"""Display one checked fixed schedule. There is no device interface."""

import argparse
import hashlib
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dry-run", required=True, action="store_true")
    p.parse_args()
    root = Path(__file__).resolve().parent
    meta = json.loads((root / "manifest.json").read_text())
    for path, check in meta["files"].items():
        f = root / path
        if (
            f.is_symlink()
            or not f.resolve().is_relative_to(root)
            or hashlib.sha256(f.read_bytes()).hexdigest() != check
        ):
            raise SystemExit("File changed")
    r = json.loads((root / "program.json").read_text())["ir"]
    d = json.loads((root / "design.json").read_text())
    if not (
        meta["dry_only"] is True
        and meta["physical_pass"] is None
        and len(r) == 2
        and r[0]["t"] == 0
        and r[1]["t"] in (2.75, 3.05)
        and [e["A"] for e in r] == ["6", "brake"]
        and all(e["ch"] == 1 and e["B"] == "0" for e in r)
        and d["motor_program"]
        == [{"t": 0, "motor": "all", "level": 6}, {"t": r[1]["t"], "motor": "all", "level": "brake"}]
    ):
        raise SystemExit("Unsupported dry schedule")
    print("DRY ONLY", meta["frame"], "· start gap 25 mm")
    for e in r:
        print(f"{e['t']:.3f} s · 1A {e['A']} · 1B {e['B']}")
    print("No signal sent. No physical result.")


if __name__ == "__main__":
    main()
