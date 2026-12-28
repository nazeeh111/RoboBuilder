"""Reserved virtual landing geometry for the final cross-model experiment."""

from __future__ import annotations

from random import Random

from forge.evidence import SPLIT
from forge.physics import Conditions
from forge.rescue import BINS, bin_reading
from forge.io import require


def cells():
    rng = Random(800173)
    columns = []
    for a, b in ((0.60, 1.04), (0.76, 1.14), (0, 0.12), (-0.001, 0.004), (0.050, 0.085)):
        col = [a + (b - a) * (i + rng.random()) / 12 for i in range(12)]
        rng.shuffle(col)
        columns.append(col)
    worlds, readings = {}, {}
    for i, (mu, speed, lag, lip, shorten) in enumerate(zip(*columns, strict=True)):
        for seed in SPLIT["seeds"]:
            name = f"deck{i:02d}/{seed}"
            g = Random("short-deck-v1/" + name)
            cfg = Conditions(
                grip=mu + g.uniform(-0.015, 0.015),
                power=speed + g.uniform(-0.015, 0.015),
                delay=lag,
                drag=g.uniform(0.018, 0.061),
                shift=g.uniform(-0.005, 0.005),
            )
            worlds[name] = (cfg, lip, -shorten)
            readings[name] = {}
            for kind, value in (("grip", cfg.grip), ("speed", cfg.power)):
                label = bin_reading(kind, value)
                readings[name][kind] = (
                    label if g.random() >= 0.10 else g.choice([v for v in BINS[kind] if v != label])
                )
    require(
        len(worlds) == 60 and all(0.050 <= -x[2] <= 0.085 for x in worlds.values()), "incorrect deck interval"
    )
    return worlds, readings
