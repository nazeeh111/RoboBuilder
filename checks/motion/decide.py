"""Offline, anonymous requests. Recompute the frozen choices before joining any trial outcome."""

from __future__ import annotations

import argparse
from pathlib import Path

from forge.io import ROOT, digest, read, require, save
from forge.repair.bank import development
from forge.repair.chassis import HERE
from forge.repair.isolated import isolate, version
from forge.repair.menu import catalogue


def tickets(group, clips):
    return {
        name: {
            "first": r["start"],
            "x": r["decoded"],
            "surface": "ramp" if group == "ridge" else r["surface"],
            "landing_mm": 352 if group == "ridge" else r["landing_mm"],
        }
        for name, r in sorted(clips.items())
    }


def forecasts(group, menu):
    if group == "ridge":
        return {"ramp": development(menu)}
    from checks.motion.forecasts import stored

    return stored(menu)


def predict(group, folder):
    first = read(HERE / ("deck.json" if group == "ridge" else "first.json"))
    menu = catalogue(group)
    submitted = tickets(group, first)
    # Scramble the order by a digest of the public request. No case IDs cross into the process.
    order = sorted(submitted, key=lambda name: digest(submitted[name]))
    fit = read(HERE / "fit.json")
    banks = forecasts(group, menu)
    answers = isolate(menu, banks, fit, [submitted[k] for k in order])
    result = {
        "group": group,
        "code": version(),
        "models": digest(banks),
        "fit": digest(fit),
        "inputs": digest(submitted),
        "pool": digest(menu),
        "proposals": dict(zip(order, answers, strict=True)),
    }
    dest = folder / (group + "-picks.json")
    save(dest, result)
    print("DECISIONS", group, len(answers), digest(result))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=("ridge", "new"))
    parser.add_argument("--out", type=Path, default=ROOT / "out/motion")
    o = parser.parse_args()
    result = predict(o.group, o.out)
    path = HERE / (o.group + "-picks.json")
    if path.exists():
        require(result == read(path), "prediction drift")
