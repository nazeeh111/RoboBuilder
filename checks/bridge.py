"""Run the bundled motor player through the unmodified firmware parser on a host.

By default use pipes. The optional pySerial check creates its own pseudo-terminal,
without device enumeration, user serial paths or an IR emitter. All times use a
virtual clock with the nominal pulse and repeat durations of the compiled sketch.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import select
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge import control
from forge.io import ROOT, require, sha
from forge.package import verify

FIRMWARE = ROOT / "real_world/firmware/ir_bridge"
ADAPTER = ROOT / "checks/host"


def receive(stream):
    # Read the start of the reply under a timeout. The host writes whole lines.
    require(select.select([stream], [], [], 15)[0], "firmware did not respond")
    data = stream.readline()
    require(data, "host adapter closed unexpectedly")
    return data


def frame(text):
    op, channel, left, right = text.split()
    require(op == "C" and channel == "1", "only channel-one combo commands")

    def level(value):
        return 8 if value == "brake" else int(value) & 15

    a, b = level(left), level(right)
    return (4 << 12) | (b << 8) | (a << 4) | (15 ^ 4 ^ b ^ a)


class Link:
    def __init__(self, child, serial=None):
        self.child = child
        self.serial = serial
        self.time = 0.0
        self.sent = []
        self.closed = False
        self.frames = 0

    def advance(self, delay):
        self.time += delay

    def reset_input_buffer(self):
        # The real board prints a boot greeting. Consume it before the query.
        require(self.readline() == b"OK ir-bridge 1\r\n", "missing firmware greeting")

    def write(self, packet):
        self.sent.append((self.time, packet.decode("ascii").strip()))
        return (self.serial or self.child.stdin).write(packet)

    def readline(self):
        answer = self.serial.readline() if self.serial else receive(self.child.stdout)
        if answer == b"OK\r\n":
            expected = frame(self.sent[-1][1])
            for i in range(3):
                if i:
                    require(receive(self.child.stderr) == b"gap 16\n", "repeat timing drift")
                    self.advance(0.016)
                tag, word, micros = receive(self.child.stderr).split()
                require(tag == b"frame" and int(word, 16) == expected, "wrong motor frame")
                self.advance(int(micros) * 1e-6)
                self.frames += 1
        return answer

    def close(self):
        (self.serial or self.child.stdin).close()
        self.closed = True


@contextlib.contextmanager
def virtual_bridge(exe, serial_test):
    with contextlib.ExitStack() as scope:
        channel = None
        wire = subprocess.PIPE
        if serial_test:
            import serial

            master, slave = os.openpty()
            scope.callback(os.close, master)
            scope.callback(os.close, slave)
            channel = scope.enter_context(
                serial.Serial(os.ttyname(slave), 115200, timeout=5, write_timeout=5)
            )
            wire = master
        child = subprocess.Popen([exe], stdin=wire, stdout=wire, stderr=subprocess.PIPE, bufsize=0)
        try:
            yield Link(child, channel)
        finally:
            if child.poll() is None:
                child.terminate()
            child.wait(timeout=10)
            for stream in (child.stdin, child.stdout, child.stderr):
                if stream is not None:
                    stream.close()


def check(folder, exe, serial_test):
    meta, data = control.load(folder)
    require(meta == verify(folder), "unverified build")
    require(sha(folder / "control.py") == sha(ROOT / "forge/control.py"), "player drift")
    for name in ("ir_bridge.ino", "ir_protocol.h"):
        require(sha(folder / "ir_bridge" / name) == sha(FIRMWARE / name), "different bridge firmware")
    with virtual_bridge(exe, serial_test) as link, contextlib.redirect_stdout(io.StringIO()):
        control.drive(link, data, lambda: link.time, link.advance)
    require(link.closed and link.sent[0][1] == "?" and link.sent[-1][1] == "C 1 0 0", "session drift")
    require(link.frames == 3 * (len(link.sent) - 1), "missing frame")
    launch = link.sent[1][0]
    log = [(t - launch, cmd) for t, cmd in link.sent[1:-1]]
    commands = data["ir"]
    for i, evt in enumerate(commands):
        end = commands[i + 1]["t"] if i + 1 < len(commands) else evt["t"] + 5.0
        here = [(t, cmd) for t, cmd in log if evt["t"] - 1e-8 <= t < end - 1e-8]
        require(here and abs(here[0][0] - evt["t"]) <= 0.006, "missed scheduled transition")
        require(all(cmd == control.command(evt) for _, cmd in here), "wrong output or stale refresh")
        require(all(t <= end - 0.15 + 1e-8 for t, _ in here[1:]), "refresh too close to boundary")
    require(abs(link.sent[-1][0] - launch - commands[-1]["t"] - 5.0) <= 0.006, "wrong brake window")
    print(meta["variant"], link.frames, "virtual frames, last event", commands[-1]["t"], flush=True)


def run(release, serial_test=False):
    require(
        sha(FIRMWARE / "ir_bridge.ino") == "2967d224d7df2e68fdfa0502292c7122b71224a5182aed9c904e738896d4a62c",
        "unexpected sketch",
    )
    require(
        sha(FIRMWARE / "ir_protocol.h") == "a60e7b034b7d3c46be01f415a18948a24649fd96656f6573da9669d0afe76a90",
        "unexpected IR header",
    )
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        exe = base / "bridge"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-Wall",
                "-Werror",
                "-I",
                ADAPTER,
                "-I",
                FIRMWARE,
                ADAPTER / "bridge.cpp",
                "-o",
                exe,
            ],
            check=True,
        )
        for name in ("Ridge96", "Ridge112", "RopeRetest", "Star8"):
            kit = base / name
            with ZipFile(release / (name + ".zip")) as z:
                z.extractall(kit)
            check(kit, exe, serial_test)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--serial", action="store_true", help="exercise pySerial via a newly allocated PTY")
    cli.add_argument("--builds", type=Path, default=ROOT / "builds")
    opt = cli.parse_args()
    run(opt.builds, opt.serial)
