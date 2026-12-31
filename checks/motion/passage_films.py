"""Post-score demonstrations of the same failed build, proposed timer and live recovery."""

import base64

from checks.motion.beam_test import FIRST, RETRY, config, plan, trial
from checks.motion.records import emit
from forge.io import ROOT, read, require, sha

EXAMPLES = {
    "launch": ("195/01/B88", "first", "first"),
    "stale": ("195/01/B88", "retry", "first"),
    "watch": ("195/01/B88", "retry", "bare"),
    "miss": ("215/00/D112", "first", "first"),
}


def make(out):
    data = {}
    for name, (key, stage, arm) in EXAMPLES.items():
        item = plan()[key]
        initial = read(FIRST)["runs"][key]
        if stage == "first":
            source = initial
            command = 3050
        else:
            source = read(RETRY)["runs"][key][arm]
            command = initial["actions"][arm]
        path = out / f"passage-{name}-SIM.mp4"
        row, _ = trial(out / name, item, stage, command, film=path)
        require(
            all(
                row[k] == source[k]
                for k in ("bare", "red", "ms", "design_sha256", "brakes", "held", "crossed", "failure")
            ),
            "the new render disagrees with the locked case",
        )
        data[name] = {
            "calibration": config(item, stage)["bare"],
            "sha256": sha(path),
            "program_ms": row["ms"],
            "case": key,
            "stage": stage,
            "arm": arm,
            "first_frame": row["bare"]["frame"],
            "film": base64.b64encode(path.read_bytes()).decode(),
        }
    emit("passage-films", data)


if __name__ == "__main__":
    make(ROOT / "out/passage-films")
