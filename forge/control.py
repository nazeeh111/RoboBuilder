"""Bounded, dry-by-default player copied into each build package.

An authorized bench operator must deliberately specify the serial device and
the campaign's design prefix. No device discovery, networking or auto-retry.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path


def load(folder):
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text())
    for name in ("design.json", "program.json"):
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != manifest["files"][name]:
            raise ValueError(f"changed {name}")
    if manifest.get("design_sha256") != manifest["files"]["design.json"]:
        raise ValueError("design identity changed")
    data = json.loads((folder / "program.json").read_text())
    if data["box_direct"] or data["receivers"] != 1:
        raise ValueError("one IR receiver required")
    previous = -1.0
    valid = {"brake"} | {str(i) for i in range(-7, 8)}
    for event in data["ir"]:
        if (
            type(event["ch"]) is not int
            or event["ch"] != 1
            or type(event["t"]) not in (float, int)
            or event["A"] not in valid
            or event["B"] not in valid
            or not 0 <= event["t"] <= 60
            or event["t"] - previous < 0.099
        ):
            raise ValueError("invalid or overlapping command")
        previous = event["t"]
    if not data["ir"] or data["ir"][0]["t"] != 0:
        raise ValueError("no initial event")
    if not data["motors"] or any(
        m["output"] not in ("A", "B") or data["ir"][-1][m["output"]] != "brake" for m in data["motors"]
    ):
        raise ValueError("no brake")
    return manifest, data


def command(event):
    return f"C {event['ch']} {event['A']} {event['B']}"


def write_line(bridge, text):
    packet = (text + "\n").encode("ascii")
    if bridge.write(packet) != len(packet):
        raise RuntimeError("incomplete serial write")


def expect(bridge, reply):
    # A timeout can return an unterminated prefix. Only accept a complete line.
    if bridge.readline() not in (reply + b"\n", reply + b"\r\n"):
        raise RuntimeError("missing or unexpected bridge response")


def drive(bridge, data, clock=time.monotonic, sleep=time.sleep):
    """Send a bounded combination schedule. Never catch up by bursting old commands."""
    release = False
    completed = False

    def issue(event):
        nonlocal release
        # A failed write may leave an incomplete command in the bridge. Never
        # append another line to an unknown parser state, even a release.
        release = False
        write_line(bridge, command(event))
        release = True
        expect(bridge, b"OK")

    try:
        sleep(2.0)
        bridge.reset_input_buffer()
        write_line(bridge, "?")
        expect(bridge, b"OK ir-bridge 1")
        for i in (3, 2, 1):
            print(i, flush=True)
            sleep(1)
        print("GO", flush=True)
        t0 = clock()
        for i, event in enumerate(data["ir"]):
            last = i + 1 == len(data["ir"])
            until = event["t"] + 5.0 if last else data["ir"][i + 1]["t"]
            now = clock() - t0
            if now > event["t"] + 0.10 or now >= until:
                raise RuntimeError("late command")
            issue(event)
            next_refresh = now + 0.30
            while True:
                now = clock() - t0
                if now >= until:
                    break
                # Guard the actual dispatch time. An OS pause can move a
                # previously scheduled refresh into the next event's slot.
                if next_refresh <= now <= until - 0.15:
                    if now > next_refresh + 0.10:
                        raise RuntimeError("late refresh")
                    issue(event)
                    next_refresh = now + 0.30
                sleep(0.005)
        completed = True
    finally:
        try:
            if release:
                write_line(bridge, "C 1 0 0")
                if completed:
                    expect(bridge, b"OK")
        finally:
            bridge.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--port", help="authorized isolated bench serial device")
    parser.add_argument("--arm", help="first 12 characters of the design SHA-256")
    args = parser.parse_args()
    manifest, schedule = load(Path(__file__).resolve().parent)
    for event in schedule["ir"]:
        print(f"{event['t']:6.2f} s  {command(event)}")
    if args.dry_run or not (args.arm or args.port):
        print("Dry run. No device opened.")
        return
    if manifest.get("dry_only") is not False:
        parser.error("mechanical review pending, dry run only")
    if (
        not args.port
        or args.arm != manifest["files"]["design.json"][:12]
        or manifest.get("official_pass") is not True
    ):
        parser.error("live mode requires a verified package, port and matching design prefix")
    if (
        input("Confirm approved isolated bench, clear course and operator at power cut-off. Type READY: ")
        != "READY"
    ):
        parser.error("cancelled")
    import serial

    drive(serial.Serial(args.port, 115200, timeout=0.20, write_timeout=0.15), schedule)


if __name__ == "__main__":
    main()
