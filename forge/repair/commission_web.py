"""Build the dry offline drawing selector from design screens. No challenge evidence here."""

from __future__ import annotations

import csv
import tempfile
from io import StringIO
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile

from checks.motion.commission_screen import TASK, replay
from forge.io import read, require
from forge.repair.commission import FRAMES, decide, task_plan
from forge.repair.commission_pack import PHRASES, fixed
from forge.repair.passage_pack import export
from forge.viewer_export import encoded


def choose_data(fast=None):
    task = read(TASK)
    outcomes = replay()
    base = task_plan(task)
    full = decide(task, base, outcomes)
    options = {}
    for frame in ("new", *FRAMES):
        values = options[frame] = {}
        for n in range(1, len(base["matches"]) + 1):
            for subset in combinations(sorted(base["matches"]), n):
                p = {
                    **base,
                    "installed": None if frame == "new" else frame,
                    "matches": {k: base["matches"][k] for k in subset},
                    "checks_needed": 18 * len(subset),
                }
                r = decide(task, p, outcomes)
                values["/".join(subset)] = {k: r[k] for k in ("selected", "action", "why", "measurement")}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        fixed_path = fast or root / "P88Fixed.zip"
        if fast is None:
            fixed(root / "kit", "P88", 2750, task)
            export(root / "kit", fixed_path)
        with ZipFile(fixed_path) as z:
            inventory = list(csv.DictReader(StringIO(z.read("inventory.csv").decode())))
        require(sum(int(r["used"]) for r in inventory) == 31, "unexpected inventory")
        programs = {v["selected"] for series in options.values() for v in series.values() if v["selected"]}
        require(
            programs == {"P88/early", "P88/camera", "P96/camera"},
            "new program needs an independently checked packet",
        )
        return {
            "request": task,
            "required": inventory,
            "hypotheses": base["matches"],
            "stock": base["parts"],
            "menu": options,
            "policy": PHRASES,
            "fixed": encoded(fixed_path.read_bytes()),
            "panel": {
                name: {
                    key: {k: v[k] for k in ("passes", "strict", "min_margin_mm")} for key, v in views.items()
                }
                for name, views in full["checks"].items()
            },
        }
