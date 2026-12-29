"""Forecasts used by the controller, kept separate from the 3D evaluator.

A forecast contains the expected track and the minimum usable landing length.
The old drive library uses earlier development observations. For new layouts
the independent C++ solver predicts what a marker should do on a public drawing.
"""

from __future__ import annotations

import random

from forge.io import ROOT, STUDY, digest, read, require, sha
from forge.physics import Conditions, record, simulate
from forge.repair.video import HORIZON


def development(menu):
    """The previously published, longer-deck development population only."""
    source = read(STUDY / "spatial/oracle.json")
    sign = read(STUDY / "agreement/fit.json")["engines"]["spatial"]["digest"]
    require(digest(source) == sign, "development data changed")
    rows = []
    for name, sample in sorted(source.items()):
        require(set(sample) == menu.keys(), "incorrect development menu")
        trial = {}
        for key, outcome in sorted(sample.items()):
            x = outcome["track_px"]
            # Zero signals a failed prediction. A successful development track
            # still needs to fit the actual landing in the publicly supplied task.
            edge = max(x) * 5 + 1000 * menu[key]["model"]["front"]
            trial[key] = {"x": x[:HORIZON], "edge": round(edge, 3) if outcome["passed"] else None}
        rows.append({"fold": name.split("/")[0], "forecasts": trial})
    return rows


def prior():
    """Fixed exploratory quadrature. No actual terrain setting is an input."""
    r = random.Random(49879)
    count = 144
    cols = []
    for low, high in ((0.51, 1.1), (0.63, 1.25), (0, 0.15), (0.014, 0.072), (-0.006, 0.006)):
        col = [low + (high - low) * (i + r.random()) / count for i in range(count)]
        r.shuffle(col)
        cols.append(col)
    for mu, power, lag, drag, shift in zip(*cols, strict=True):
        yield Conditions(grip=mu, power=power, delay=lag, drag=drag, shift=shift)


def native_prediction(item, drawing, result):
    raw = result["trace"]
    x = []
    for index in range(HORIZON):
        t = round(index * 0.125 / 0.02)
        if t >= len(raw):
            break
        x.append(round(200 * raw[t]["x_m"]))
    peak = max(q["x_m"] for q in raw)
    edge = 1000 * (peak + item["model"]["front"])
    # A pass on the extended test surface is useful only up to the estimated end.
    return {"x": x, "edge": round(edge, 3) if result["passed"] else None}


def project(menu, drawing, engine=None):
    """One run per candidate and assumed world. No seed or solver state from a trial."""
    require(drawing.surface != "ramp", "use the independent development observations for Ridge")
    records = []
    predictions = []
    for i, c in enumerate(prior()):
        predictions.append({"fold": i // 12, "forecasts": {}})
        for key, item in sorted(menu.items()):
            course = drawing.native(item["gap"], extended=True)
            records.append((i, key, record(item["model"], course, item["program"], c, trace=True)))
    for start in range(0, len(records), 64):
        batch = records[start : start + 64]
        results = simulate([q[2] for q in batch], engine)
        for (i, key, _), simulation in zip(batch, results, strict=True):
            predictions[i]["forecasts"][key] = native_prediction(menu[key], drawing, simulation)
    return predictions


def valid(row, drawing):
    return row["edge"] is not None and row["edge"] <= drawing.edge


def binding(menu):
    return {"native": sha(ROOT / "native/terrain.cpp"), "designs": {k: v["sha256"] for k, v in menu.items()}}
