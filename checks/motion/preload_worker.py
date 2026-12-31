"""Isolated preloaded brake. No filesystem access after importing the optical reader."""

import json
import sys

from preload import Reader


def main():
    def reject(operation, _args):
        if operation in ("open", "os.system", "subprocess.Popen") or operation.startswith("socket."):
            raise PermissionError("only the frame stream is available")

    sys.addaudithook(reject)
    pipe = sys.stdin.buffer
    setup = json.loads(pipe.readline())
    if set(setup) != {"camera", "mode", "times"}:
        raise ValueError("unexpected input")
    reader = Reader(setup["camera"], setup["times"], setup["mode"])
    while reader.result is None:
        rgb = pipe.read(320 * 180 * 3)
        if not rgb:
            break
        data, reply = reader.observe(rgb)
        print(json.dumps([data.hex(), reply]), flush=True)


if __name__ == "__main__":
    main()
