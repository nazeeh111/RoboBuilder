"""No solver calls, hidden state or outcomes when choosing a wheel change."""

from __future__ import annotations

import json
import sys

from forge.io import require
from forge.repair.geometry import RULES, Profile, choose
from forge.repair.video import Observation


def main():
    def restricted(event, _args):
        if event in ("open", "os.system", "subprocess.Popen") or event.startswith("socket."):
            raise PermissionError("no access to additional measurements")

    sys.addaudithook(restricted)
    job = json.load(sys.stdin)
    require(set(job) == {"menu", "shapes", "tickets"}, "unrecognized request")
    answer = []
    for case in job["tickets"]:
        require(set(case) == {"first", "x", "surface", "dimension", "landing_mm"}, "unrecognized channel")
        draw = Profile(case["surface"], case["dimension"], case["landing_mm"])
        actions = {}
        for mode in RULES:
            rec = choose(case["first"], Observation(tuple(case["x"])), draw, job["menu"], job["shapes"], mode)
            actions[mode] = rec["chosen"]
        answer.append(actions)
    print(json.dumps(answer, allow_nan=False, sort_keys=True))
