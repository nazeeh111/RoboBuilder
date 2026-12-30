"""Isolated one-frame RGB client. The scene, commands and outcomes are inaccessible."""

from __future__ import annotations

import json
import sys

if __package__:
    from forge.repair.latch import BrakeLatch
else:
    from latch import BrakeLatch


def position(frame, origin, scale):
    r, g, b = frame[0::3], frame[1::3], frame[2::3]
    pixels = [
        i
        for i, v in enumerate(r)
        if v > 120 and v - g[i] > 68 and v - b[i] > 64 and g[i] < 150 and b[i] < 150
    ]
    if not 5 <= len(pixels) <= 600:
        return None
    xs = [p % 320 for p in pixels]
    if max(xs) - min(xs) > 32 or max(pixels) // 320 - min(pixels) // 320 > 32:
        return None
    return round((round(sum(xs) / len(xs), 2) - 320 * origin) * 200 / scale)


def main():
    def reject(event, _args):
        if event in ("open", "os.system", "subprocess.Popen") or event.startswith("socket."):
            raise PermissionError("only stdin and stdout are available")

    sys.addaudithook(reject)
    source = sys.stdin.buffer
    config = json.loads(source.readline())
    if (
        set(config) != {"direction", "pixels_per_m", "go_s", "origin_fraction"}
        or config["direction"] != "right"
        or config["go_s"] != 0
    ):
        raise ValueError("bad optical calibration")
    controller = BrakeLatch()
    while controller.choice is None:
        data = source.read(320 * 180 * 3)
        if not data:
            break
        if len(data) != 320 * 180 * 3:
            raise ValueError("incomplete camera sample")
        x = position(data, config["origin_fraction"], config["pixels_per_m"])
        print(json.dumps({"x": x, "event": controller.push(x)}, allow_nan=False), flush=True)
