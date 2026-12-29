"""Run the unchanged three-trajectory gate without viewing any new course trials."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from forge.io import ROOT, digest, read, require, save, sha
from forge.judge import check_binding, official
from forge.repair.chassis import HERE, submissions


def check(folder, simulate, wheels=False):
    from forge.repair.wheels import cases

    name = "wheels.json" if wheels else "qualification.json"
    stored = {} if simulate else read(HERE / name)["verdicts"]
    results = {}
    for key, path in (cases if wheels else submissions)(folder / "programs"):
        v = official(path, "ramp", 1) if simulate else stored[key]
        check_binding(v, path, "ramp", 1)
        require(v["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"), "unexpected engine")
        require(v["validate"]["ok"] and not v["review_critical"], "invalid reference build")
        require(
            len(v["nudges"]) == 2 and all(not t.get("error") for t in [v["plain"], *v["nudges"]]),
            "missing trajectory",
        )
        results[key] = v
        print("QUALIFIED", json.dumps([key, v], separators=(",", ":"), allow_nan=False), flush=True)
    require(
        len(results) == (20 if wheels else 15) and (simulate or results == stored),
        "incomplete reference study",
    )
    save(folder / name, results)
    print("REFERENCE_PROOF", digest(results), sum(int(v["passed"]) for v in results.values()), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulate", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "out/motion-gate")
    parser.add_argument("--wheels", action="store_true")
    opts = parser.parse_args()
    check(opts.out, opts.simulate, opts.wheels)
