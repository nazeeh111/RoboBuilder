"""Use the frozen three-condition reference rows with the identical first/retry parameter vector."""

from __future__ import annotations

import hashlib

from checks.motion.mount_test import (
    INITIAL,
    cases,
    freeze,
    inventory_check,
    packed,
    trial,
)
from checks.motion.records import emit
from forge.io import ROOT, require, save


def run(home):
    data = {"lock": freeze(), "programs": inventory_check(home / "catalogue"), "runs": {}}
    traces = {}
    for key, item in cases("reference", None).items():
        # The acquisition adapter indexes a "first" or "retry" vector.
        # "reference" is a study name and has no vector of its own.
        require(item["first"] == item["retry"], "different reference settings")
        row, pose = trial(home / key, item, "first", INITIAL, ref=int(key.split("/")[1]))
        if pose is not None:
            token = hashlib.sha256(pose).hexdigest()
            row["poses"] = token
            traces[token] = packed(pose)
        data["runs"][key] = row
        print("MEASURE", key, row["held"], flush=True)
    save(home / "reference.json", data)
    save(home / "samples.json", traces)
    emit("mount-reference", data)
    emit("wheels-reference", traces)


if __name__ == "__main__":
    run(ROOT / "out/mount-reference")
