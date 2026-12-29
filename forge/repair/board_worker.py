"""Reproduce four choices without access to case identifiers or files."""

import json
import sys

from forge.io import require
from forge.repair.board import parse
from forge.repair.salvage import METHODS, repair
from forge.repair.video import Observation


def main():
    def reject(event, args):
        if event in ("open", "os.system", "subprocess.Popen") or event.startswith("socket."):
            raise PermissionError("additional inputs forbidden")

    sys.addaudithook(reject)
    data = json.load(sys.stdin)
    require(set(data) == {"menu", "shapes", "tickets"}, "unknown batch field")
    answers = []
    for ticket in data["tickets"]:
        require(set(ticket) == {"first", "x", "drawing"}, "unknown input channel")
        obs = Observation(tuple(ticket["x"]))
        board = parse(ticket["drawing"])
        answers.append(
            {
                mode: repair(ticket["first"], obs, board, data["menu"], data["shapes"], mode)["chosen"]
                for mode in METHODS
            }
        )
    print(json.dumps(answers, sort_keys=True, allow_nan=False))
