"""Fit before new held-out simulations. The test parameter generator is never imported."""

from pathlib import Path
import sys
import argparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.rescue import cells
from forge.agreement import HOME, fit_engine, samples
from forge.rescue import bin_reading
from forge.io import ROOT, save, require, read


def fit():
    development, _ = cells()
    require(all(margin >= -0.045 for _, _, margin in development.values()), "reserved landing leaked")
    bins = {
        name: {"grip": bin_reading("grip", c.grip), "speed": bin_reading("speed", c.power)}
        for name, (c, _, _) in development.items()
    }
    return {"engines": {k: fit_engine(bank) for k, bank in samples().items()}, "bins": bins}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "out/agreement-fit.json")
    args = parser.parse_args()
    result = fit()
    save(args.out, result)
    if (HOME / "fit.json").exists():
        require(result == read(HOME / "fit.json"), "different simulated development fit")
    for label, value in result["engines"].items():
        print(
            label,
            value["frames"],
            value["mismatch"],
            value["loss"],
            "cells",
            len(value["grid"][0]["by_cell"]),
        )
