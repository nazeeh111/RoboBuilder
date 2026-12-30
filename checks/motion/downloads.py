"""Check downloads with Python's independent ZIP reader and exact original Ramp 1 evidence."""

from __future__ import annotations

import argparse
import csv
import json
import tempfile
from pathlib import Path
from zipfile import ZipFile

from forge.io import read, require
from forge.repair.kit import construct, lookup
from robobuilder.real import schedule


def check(folder):
    for case, token in [
        ("rails", "pair-112-8x24-d3"),
        ("brake", "pair-96-8x24-d2@3850"),
        ("wheels", "L80-large-4"),
        ("stop", None),
    ]:
        with ZipFile(folder / (case + ".zip")) as z:
            require(z.testzip() is None and len(set(z.namelist())) == len(z.namelist()), "broken ZIP")
            require(all(Path(k).name == k and not k.startswith(".") for k in z.namelist()), "unsafe name")
            require(
                {
                    "CHANGE.md",
                    "setup.json",
                    "stock.json",
                    "track.json",
                    "NOTICE.md",
                    "LICENSE",
                    "LICENSE-BSD",
                    "LICENSE-DATA",
                }
                <= set(z.namelist()),
                "missing context or notices",
            )
            audit = json.loads(z.read("diagnostics.json"))
            require(audit["hardware_enabled"] is False, "live action")
            if case == "brake":
                require(
                    audit["reference"]["held"] == 0
                    and "0/5 held" in z.read("CHANGE.md").decode()
                    and z.read("CHANGE.md").startswith(b"# Stop"),
                    "missing stop warning",
                )
            if token is None:
                require(
                    not any(k in z.namelist() for k in ("design.json", "program.json", "assembly.json")),
                    "stop contains commands",
                )
                continue
            with tempfile.TemporaryDirectory() as tmp:
                _, path = construct(token, Path(tmp))
                require(
                    path.read_bytes() == z.read("design.json") and lookup(token, path)["passed"],
                    "incorrect design",
                )
                require(
                    json.loads(z.read("program.json")) == schedule(str(path), "ramp", 1), "incorrect timeline"
                )
                parts = [n for step in json.loads(z.read("assembly.json")) for n in step["parts"]]
                require(sorted(parts) == sorted(p["name"] for p in read(path)["parts"]), "unplaced parts")
                rows = list(csv.DictReader(z.read("inventory.csv").decode().splitlines()))
                require(
                    sum(int(r["used"]) for r in rows) == len(parts)
                    and all(int(r["stock"]) - int(r["used"]) == int(r["left"]) >= 0 for r in rows),
                    "inventory mismatch",
                )
        print("Verified", case, token)


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("folder", type=Path)
    check(cmd.parse_args().folder)
