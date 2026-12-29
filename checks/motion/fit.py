"""Select smoothing on 12 development cells. No short deck or new geometry is read here."""

from __future__ import annotations

import argparse
import math
from collections import defaultdict
from pathlib import Path

from forge.io import ROOT, digest, save
from forge.repair.bank import development
from forge.repair.menu import catalogue
from forge.repair.policy import distance, view


def fit(menu, scenarios):
    table = defaultdict(lambda: defaultdict(list))
    for key, start in menu.items():
        threshold = (416.151 + 1000 * start["model"]["back"]) / 5
        others = sorted(set(menu) - {key})
        failures = [r for r in scenarios if r["forecasts"][key]["edge"] is None]
        points = [view(r["forecasts"][key]["x"], threshold) for r in failures]
        passed = [[r["forecasts"][k]["edge"] is not None for k in others] for r in failures]
        for i, row in enumerate(failures):
            pool = [j for j, d in enumerate(failures) if d["fold"] != row["fold"]]
            for arm in ("coarse", "before", "after", "motion"):
                ds = [distance(points[i], points[j], arm) for j in pool]
                minimum = min(ds)
                for scale in (0.65, 1.0, 1.5, 2.0, 3.0, 5.0, 8.0):
                    weights = [math.exp(-0.5 * (d - minimum) / (scale * scale)) for d in ds]
                    total = sum(weights)
                    loss = 0
                    for col, truth in enumerate(passed[i]):
                        chance = sum(w for w, j in zip(weights, pool, strict=True) if passed[j][col]) / total
                        loss += (chance - truth) ** 2
                    table[(arm, scale)][row["fold"]].append(loss / len(others))
    trials = []
    for (arm, scale), folds in sorted(table.items()):
        errors = {k: round(sum(v) / len(v), 10) for k, v in folds.items()}
        trials.append(
            {
                "arm": arm,
                "width": scale,
                "folds": errors,
                "error": round(sum(errors.values()) / len(errors), 10),
            }
        )
    return {
        "development": digest(scenarios),
        "cv": trials,
        "width": {
            mode: min((t for t in trials if t["arm"] == mode), key=lambda t: (t["error"], -t["width"]))[
                "width"
            ]
            for mode in ("coarse", "before", "after", "motion")
        },
        "rebuild_floor": 0.60,
        "patch_floor": 0.12,
        "distance_limit": 7.0,
        "tolerance": 0.25,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "out/motion-fit.json")
    args = parser.parse_args()
    menu = catalogue("ridge")
    result = fit(menu, development(menu))
    print(
        "CV",
        result["width"],
        {m: min(t["error"] for t in result["cv"] if t["arm"] == m) for m in result["width"]},
    )
    save(args.out, result)
