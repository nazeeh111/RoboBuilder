"""Verify the single CC BY 4.0 author redesign against the trial index.

Do not retrieve any videos or execute files from the dataset. Use only
the one JSON program whose SHA-256 was checked by the official simulator.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.native_video import REDESIGN, pull
from forge.design import inspect
from forge.io import ROOT, STUDY, read, require, sha
from forge.trials import source


def main():
    cmd = argparse.ArgumentParser()
    cmd.add_argument("--out", type=Path, default=ROOT / "out" / "public")
    cmd.add_argument("--export", action="store_true", help="show redistributable JSON for review")
    args = cmd.parse_args()
    r = source()["designs"][REDESIGN]
    expected = read(STUDY / "trials/retake.json")["verdict"]["sha256"]
    require(expected == r["design_sha256"], "trial and current-rule check do not match")
    path = pull(args.out, REDESIGN, expected, 2 * 1024 * 1024)
    data = read(path)
    require(data["parts"] and data["connections"], "malformed reference")
    result = inspect(path, {"bench": "rope", "level": 1, "inventory": "upstream"})
    print("DESIGN_CHECK", result["ok"], result["errors"], result["warnings"], sha(path), flush=True)
    if args.export:
        print("CC BY 4.0 | DeCoDELab RoboBuilder | " + REDESIGN)
        raw = path.read_text()
        for i in range(0, len(raw), 768):
            print("ROPE_JSON", i, json.dumps(raw[i:i+768]))
    else:
        require(sha(ROOT / "examples/rope-retest.json") == expected, "reference program drift")


if __name__ == "__main__":
    main()
