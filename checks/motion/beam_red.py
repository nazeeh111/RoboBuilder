"""Isolated marked comparison. Only the marked camera and measured geometry are visible."""

import json
import sys

from beam import red_event
from rgb_worker import position


def main():
    def reject(operation, _args):
        if operation in ("open", "os.system", "subprocess.Popen") or operation.startswith("socket."):
            raise PermissionError("only the camera stream is available")

    sys.addaudithook(reject)
    source = sys.stdin.buffer
    cfg = json.loads(source.readline())
    if set(cfg) != {"origin", "pixels_per_m", "mirrored", "span_mm", "crest_mm"}:
        raise ValueError("unrecognized camera")
    xs = []
    while True:
        rgb = source.read(320 * 180 * 3)
        if not rgb:
            break
        x = position(rgb, cfg["origin"] / 320, cfg["pixels_per_m"])
        if x is not None and cfg["mirrored"]:
            x = -x
        xs.append(x)
        e = red_event(xs, cfg["span_mm"], cfg["crest_mm"])
        print(json.dumps([x, e if e["reason"] != "incomplete" else None]), flush=True)
        if e["reason"] != "incomplete":
            break


if __name__ == "__main__":
    main()
