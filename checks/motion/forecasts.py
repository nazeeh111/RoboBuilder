"""Generate the C++ predictions on public drawings. This process has no test cases."""

from __future__ import annotations

import argparse
from pathlib import Path

from checks.motion.records import emit
from forge.io import ROOT, digest, read, require, save
from forge.repair.bank import binding, project
from forge.repair.chassis import HERE
from forge.repair.menu import catalogue
from forge.repair.surfaces import NEW, Drawing


def stored(menu):
    obj = read(HERE / "forecasts.json")
    require(obj["compiler"] == binding(menu) and set(obj["models"]) == set(NEW), "prediction library drift")
    for model in obj["models"].values():
        require(
            len(model) == 144 and all(set(row["forecasts"]) == menu.keys() for row in model),
            "missing predicted motion",
        )
    return obj["models"]


def generate(folder):
    menu = catalogue("new")
    models = {}
    for name in NEW:
        models[name] = project(menu, Drawing(name, 352))
        print("PLANNER", name, len(models[name]), digest(models[name]), flush=True)
    return {"models": models, "compiler": binding(menu)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "out/inference")
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    result = generate(args.out)
    if args.export:
        emit("forecasts", result)
    save(args.out / "forecasts.json", result)
    print("PLANNER_DIGEST", digest(result))
