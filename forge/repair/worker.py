"""Pure controller entry point. The caller streams anonymous camera evidence."""

from __future__ import annotations

import json
import sys

from forge.io import require
from forge.repair.editor import EDITORS, edit
from forge.repair.policy import ARMS, decide
from forge.repair.surfaces import Drawing
from forge.repair.video import HORIZON, Observation


def run(ticket, menu, models, fit):
    require(set(ticket) == {"first", "x", "surface", "landing_mm"}, "unexpected controller input")
    drawing = Drawing(ticket["surface"], ticket["landing_mm"])
    first = ticket["first"]
    obs = Observation(tuple(ticket["x"]))
    require(first in menu and len(obs.x) <= HORIZON, "unknown robot or observation")
    result = {}
    for mode in ARMS:
        proposal = decide(first, obs, menu, drawing, models[drawing.surface], fit, mode)
        result[mode] = proposal["chosen"]
    for mode in EDITORS:
        result[mode] = edit(menu[first], obs, drawing, mode)["end_ms"]
    return result


def main():
    # All imports have completed. No file access in prediction or observation parsing.
    def reject(event, _args):
        if event in ("open", "os.system", "subprocess.Popen") or event.startswith("socket."):
            raise PermissionError("prediction must use the supplied data only")

    sys.addaudithook(reject)
    data = json.load(sys.stdin)
    require(set(data) == {"menu", "models", "fit", "tickets"}, "unexpected decision bundle")
    answers = [run(s, data["menu"], data["models"], data["fit"]) for s in data["tickets"]]
    print(json.dumps(answers, allow_nan=False, sort_keys=True))
