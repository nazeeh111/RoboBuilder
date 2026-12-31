"""Run the original bare reader on a designated strip, without a simulator or outcome channel."""

import json
import sys

from beam import Beam, sample


def main():
    def reject(operation, _args):
        if operation in ("open", "os.system", "subprocess.Popen") or operation.startswith("socket."):
            raise PermissionError("camera pipe only")

    sys.addaudithook(reject)
    source = sys.stdin.buffer
    pos = json.loads(source.readline())
    if set(pos) != {"x", "y"} or len(pos["x"]) != 3 or len(pos["y"]) != 5:
        raise ValueError("unexpected field")
    reader = Beam()
    while reader.result is None:
        im = source.read(320 * 180 * 3)
        if not im:
            break
        patch = sample(im, pos)
        e = reader.push(patch)
        print(json.dumps([patch, {k: e[k] for k in ("frame", "reason")} if e else None]), flush=True)


if __name__ == "__main__":
    main()
