"""Fit a one-dimensional measurement rule using only the closed first restart study."""

from __future__ import annotations

from checks.motion.landmark_test import ANGLES, FIRST, RETRY
from forge.io import read, require, save, sha
from forge.repair.chassis import HERE
from forge.repair.window import score

MODEL = HERE / "window-fit.json"


def fit():
    data = read(FIRST)["runs"]
    grades = read(RETRY)
    require(grades["first_sha256"] == sha(FIRST), "unbound development grades")
    records = [
        (
            int(key.split("/")[0]),
            score(data[key]["event"]),
            int(v["first_film"]["held"]),
            int(v["live"]["held"]),
        )
        for key, v in grades["runs"].items()
    ]
    require(len(records) == 64, "wrong development population")

    def table(rows):
        return [
            {
                "cutoff": k,
                "held": sum(l if s >= k else f for _, s, f, l in rows),
                "observed": sum(s >= k for _, s, _, _ in rows),
            }
            for k in range(34)
        ]

    def select(rows):
        return max(table(rows), key=lambda r: (r["held"], -r["observed"], r["cutoff"]))

    return {
        "first_sha256": sha(FIRST),
        "development_sha256": sha(RETRY),
        "curve": table(records),
        "selected": select(records),
        "without_angle": {str(a): select([r for r in records if r[0] != a]) for a in ANGLES},
    }


if __name__ == "__main__":
    model = fit()
    require(not MODEL.exists() or read(MODEL) == model, "fit already deposited")
    if not MODEL.exists():
        save(MODEL, model)
    print(model["selected"], model["without_angle"])
