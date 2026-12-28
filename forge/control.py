"""Bounded, dry-by-default player copied into each build package.

An authorized bench operator must deliberately specify the serial device and
the campaign's design prefix. No device discovery, networking or auto-retry.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time


def load(folder):
    folder = Path(folder)
    manifest = json.loads((folder/"manifest.json").read_text())
    for name in ("design.json", "program.json"):
        if hashlib.sha256((folder/name).read_bytes()).hexdigest() != manifest["files"][name]:
            raise ValueError(f"changed {name}")
    data = json.loads((folder/"program.json").read_text())
    if data["box_direct"] or data["receivers"] != 1:
        raise ValueError("one IR receiver required")
    previous = -1.
    valid = {"brake"} | {str(i) for i in range(-7,8)}
    for event in data["ir"]:
        if (event["ch"] != 1 or event["A"] not in valid or event["B"] not in valid
                or not 0 <= event["t"] <= 60 or event["t"] - previous < .099):
            raise ValueError("invalid or overlapping command")
        previous = event["t"]
    if not data["ir"] or data["ir"][0]["t"] != 0:
        raise ValueError("no initial event")
    if any(data["ir"][-1][m["output"]] != "brake" for m in data["motors"]):
        raise ValueError("no brake")
    return manifest, data


def command(event):
    return f"C {event['ch']} {event['A']} {event['B']}"


def transact(bridge, text):
    bridge.write((text+"\n").encode("ascii"))
    response = bridge.readline().strip()
    expected = b"OK ir-bridge 1" if text == "?" else b"OK"
    if response != expected:
        raise RuntimeError("missing or unexpected bridge response")


def drive(bridge, data, clock=time.monotonic, sleep=time.sleep):
    """No retry on uncertain delivery. Only combination messages with a receiver timeout."""
    try:
        sleep(2.0)
        bridge.reset_input_buffer()
        transact(bridge, "?")
        for i in (3, 2, 1):
            print(i, flush=True)
            sleep(1)
        print("GO", flush=True)
        t0 = clock()
        for i, event in enumerate(data["ir"]):
            until = data["ir"][i+1]["t"] if i+1 < len(data["ir"]) else event["t"] + 5.0
            if clock()-t0 > event["t"]+.10:
                raise RuntimeError("late command")
            transact(bridge, command(event))
            next_refresh = event["t"]+.30
            while clock()-t0 < until:
                if clock()-t0 >= next_refresh and next_refresh <= until-.15:
                    transact(bridge, command(event))
                    next_refresh = clock()-t0+.30
                sleep(.005)
    finally:
        try:
            bridge.write(b"C 1 0 0\n")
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
    if manifest.get("dry_only",True):
        parser.error("mechanical review pending, dry run only")
    if (not args.port or args.arm != manifest["files"]["design.json"][:12] or
            not manifest["official_pass"]):
        parser.error("live mode requires a verified package, port and matching design prefix")
    if input("Confirm approved isolated bench, clear course and operator at power cut-off. Type READY: ") != "READY":
        parser.error("cancelled")
    import serial
    drive(serial.Serial(args.port, 115200, timeout=.20, write_timeout=.15), schedule)


if __name__ == "__main__":
    main()
