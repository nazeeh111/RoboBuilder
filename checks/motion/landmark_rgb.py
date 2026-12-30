"""This isolated process receives only the drawing, calibration and one RGB frame at a time."""

from __future__ import annotations

import json
import sys

if __package__:
    from checks.motion.rgb_worker import position
    from forge.repair.landmark import Landmark
else:
    from landmark import Landmark
    from rgb_worker import position


def client(cfg):
    if set(cfg) != {"span_mm", "crest_mm", "pixels_per_m", "origin_fraction", "direction", "go_s"}:
        raise ValueError("unexpected field")
    if (
        cfg["direction"] not in ("left", "right")
        or cfg["go_s"] != 0
        or not 0 < cfg["origin_fraction"] < 1
        or not 100 <= cfg["pixels_per_m"] <= 400
    ):
        raise ValueError("bad calibration")
    return Landmark(cfg["span_mm"], cfg["crest_mm"])


def main():
    def reject(event, _args):
        if event in ("open", "os.system", "subprocess.Popen") or event.startswith("socket."):
            raise PermissionError("only stdin and stdout are available")

    sys.addaudithook(reject)
    f = sys.stdin.buffer
    cfg = json.loads(f.readline())
    c = client(cfg)
    while c.choice is None:
        data = f.read(320 * 180 * 3)
        if not data:
            break
        if len(data) != 320 * 180 * 3:
            raise ValueError("partial frame")
        x = position(data, cfg["origin_fraction"], cfg["pixels_per_m"])
        if x is not None and cfg["direction"] == "left":
            x = -x
        print(json.dumps({"event": c.push(x), "x": x}, allow_nan=False), flush=True)
