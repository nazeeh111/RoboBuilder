"""Re-execute only interrupted trajectories with a larger elapsed-time cap. Preserve every original."""

from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

from checks.motion.cause_probe import CHECKS, design, lock, run
from checks.motion.cause_select import DATA, validate
from checks.motion.records import emit
from forge.io import read, require, sha

LIMIT = 1500
JOBS = {
    "drag-old": ("axle4", "redesign/original"),
    "drag-new": ("axle4", "redesign/redesign"),
    "power60": ("supply60", "redesign/redesign"),
    "power80": ("supply80", "redesign/redesign"),
}


def recover(job):
    require(int(os.environ["CSIM_WALL_S"]) == LIMIT, "incorrect elapsed-time cap")
    model, key = JOBS[job]
    original = read(DATA)[model]
    require(original["lock"] == lock(), "changed solver")
    rows = {}
    with tempfile.TemporaryDirectory() as tmp:
        path = design(*key.split("/"), Path(tmp))
        for test in CHECKS:
            r = original["runs"][key][test]
            if r["failure"] != "wall-clock limit":
                continue
            require(r["diverged"] and r["crossed"] is None and r["design"] == sha(path), "different timeout")
            new = run(path, "rope", 1, {}, model, test)
            validate(new, sha(path), model, test)
            # Preserve a mismatch for audit. Only the reader can join identical prefixes.
            print("SAME PREFIX", job, test, new["samples"] == r["samples"], flush=True)
            rows[test] = new
    require(len(rows) > 0, "nothing to repeat")
    emit("cap", {"job": job, "source": sha(DATA), "wall_s": LIMIT, "rows": rows})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", choices=JOBS, required=True)
    recover(parser.parse_args().job)
