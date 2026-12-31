"""Isolated unmarked camera. A single calibrated image at a time, no imports from the evaluator."""

import json
import sys

from beam import Beam, geometry, sample


def main():
    def reject(operation, _args):
        if operation in ("open", "os.system", "subprocess.Popen") or operation.startswith("socket."):
            raise PermissionError("only the camera stream is available")

    sys.addaudithook(reject)
    source = sys.stdin.buffer
    pos = geometry(json.loads(source.readline()))
    reader = Beam()
    while reader.result is None:
        rgb = source.read(320 * 180 * 3)
        if not rgb:
            break
        patch = sample(rgb, pos)
        print(json.dumps([patch, reader.push(patch)]), flush=True)


if __name__ == "__main__":
    main()
