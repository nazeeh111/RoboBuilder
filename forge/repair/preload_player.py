"""Offline player for one exact assembly. Read an 8 Hz camera prefix and print dry IR events only."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HOME = Path(__file__).resolve().parent


def fail(test, message):
    if not test:
        raise ValueError(message)


def read(p):
    return json.loads((HOME / p).read_text(encoding="utf-8"))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def integrity():
    m = read("manifest.json")
    fail(m["dry_only"] is True and m["physical_pass"] is None, "unexpected mode")
    paths = m["files"]
    for item, expected in paths.items():
        path = HOME / item
        fail(
            path.resolve().is_relative_to(HOME)
            and path.is_file()
            and not path.is_symlink()
            and sha(path) == expected,
            "changed file " + item,
        )
    d = read("design.json")
    fail(
        m["design_sha256"] == sha(HOME / "design.json") and d["name"] == m["frame"], "starting design changed"
    )
    times = m["eligible_ms"]
    fail(times and sorted(set(times)) == times and times[-1] == 3050, "wrong menu")
    for ms in times:
        folder = Path("programs") / str(ms)
        v = read(folder / "design.json")
        q = read(folder / "reference.json")
        events = read(folder / "program.json")["ir"]
        fail(
            v
            == {
                **d,
                "motor_program": [
                    {"t": 0, "motor": "all", "level": 6},
                    {"t": ms / 1000, "motor": "all", "level": "brake"},
                ],
            }
            and sha(HOME / folder / "design.json") == q["judge"]["sha256"]
            and q["judge"]["passed"]
            and len(q["stops"]) == 3
            and all(t["held"] for t in q["stops"].values()),
            "program outside stock checks",
        )
        fail(
            [(e["t"], e["ch"], str(e["A"]), str(e["B"])) for e in events]
            == [(0, 1, "6", "0"), (ms / 1000, 1, "brake", "0")],
            "wrong receiver timing",
        )
    return m


def rgb(file):
    """The input pipe must already contain 320 by 180 RGB frames at 8 Hz from GO."""
    while True:
        data = file.read(320 * 180 * 3)
        if not data:
            return
        fail(len(data) == 320 * 180 * 3, "incomplete RGB frame")
        yield data


def sample_file(p, go):
    fail(p.suffix.lower() == ".mp4" and p.is_file(), "choose a local MP4")
    fail(0 <= go <= 448, "GO must leave four seconds")
    exe = os.environ.get("RB_FFMPEG") or shutil.which("ffmpeg")
    if not exe:
        try:
            import imageio_ffmpeg
        except ImportError as exc:
            raise ValueError("use FFmpeg or pipe frames into --rgb") from exc
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    args = [
        exe,
        "-v",
        "error",
        "-nostdin",
        "-protocol_whitelist",
        "file",
        "-i",
        str(p.resolve()),
        "-vf",
        "fps=8,scale=320:180:flags=area:force_original_aspect_ratio=decrease,crop=320:180,format=rgb24",
        "-frames:v",
        str(go + 25),
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "-",
    ]
    out = subprocess.run(args, capture_output=True, check=False, timeout=75)
    stride = 320 * 180 * 3
    fail(
        out.returncode == 0 and len(out.stdout) == stride * (go + 25),
        "use a 16∶9 MP4 with at least 3.125 seconds from GO",
    )
    return (memoryview(out.stdout)[i * stride : (i + 1) * stride] for i in range(go, go + 25))


def resolve(reader, frames):
    for frame in frames:
        _, event = reader.observe(frame)
        if event:
            return event
    return reader.finish("incomplete")


def rapid(m, event, first):
    # The V kits expose no motor edit for the unqualified early branch.
    return m["frame"] in ("V88", "V96") and not first and event and event["crossed"] and event["frame"] <= 18


def show(m, event, first):
    print("DRY ONLY ·", m["frame"], "· no device or transmission")
    print(
        "Preloaded 3.05 s. Eligible earlier times",
        ", ".join(f"{v / 1000:.2f}" for v in m["eligible_ms"][:-1]),
        "s.",
    )
    if event is None:
        print("All branch files agree. Check ASSEMBLY.md and TEST.md before interpreting a clip.")
        return
    print(f"Frame {event['frame']} · {event['reason']} · {event['events']}/{event['windows']} views")
    if rapid(m, event, first):
        print("STOP · Early arrival. No stock-qualified edit for this branch.")
        print("Check GO, receiver delay, the ramp and both front spacer joints. Keep power disconnected.")
        return
    if first:
        print(
            "First recording only. Keep the assembly and 3.05 s simulation brake. Recheck the camera on the restart."
        )
        if not event["crossed"]:
            print(
                "Check both mounts, tyre movement, lighting and the landing marks. Stop for damage or a blocked path."
            )
        else:
            print(
                f"This recording alone would suggest {event['ms'] / 1000:.2f} s. Do not copy it to a different run."
            )
        return
    if event["reason"] == "incomplete":
        raise ValueError("incomplete observation, no decision exported")
    ms = event["ms"]
    if not event["advanced"]:
        print("No change. The simulation keeps the original timer. Check visibility and stopping margin.")
    else:
        print(f"Advance the simulated brake by {3050 - ms} ms for this recording only. Retain all 31 parts.")
    print("Exact files", f"programs/{ms}/")
    for e in read(f"programs/{ms}/program.json")["ir"]:
        print(f"{e['t']:.3f} s · channel {e['ch']} · 1A {e['A']} · 1B {e['B']}")
    print("The image does not establish that the robot held the landing.")


def same_json(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def check_record(m, path, verify_first=None, verify_retry=None):
    """Recompute trigger events from only the pixels saved in a browser decision."""
    from preload import Reader

    fail(path.stat().st_size <= 1_000_000, "too much data for two readings")

    def unique(items):
        fail(len(dict(items)) == len(items), "duplicate key")
        return dict(items)

    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    fail(
        set(data)
        == {"format", "dry_only", "physical_pass", "frame", "design_sha256", "observations", "program_ms"}
        and data["format"] == "preload-reading-1"
        and data["dry_only"] is True
        and data["physical_pass"] is None
        and data["frame"] == m["frame"]
        and data["design_sha256"] == m["design_sha256"],
        "wrong packet or source",
    )
    obs = data["observations"]
    fail(set(obs) in ({"first"}, {"first", "retry"}), "wrong observations")
    if verify_first or verify_retry:
        fail(verify_first and bool(verify_retry) == ("retry" in obs), "provide every original clip")
    hashes = set()
    latest = None
    for label, film in (("first", verify_first), ("retry", verify_retry)):
        if label not in obs:
            continue
        r = obs[label]
        fail(set(r) == {"sha256", "a", "b", "go_frame", "samples", "event"}, "wrong sample fields")
        h = r["sha256"]
        fail(
            len(h) == 64 and all(x in "0123456789abcdef" for x in h) and h not in hashes,
            "reused or invalid source",
        )
        hashes.add(h)
        cal = {"a": r["a"], "b": r["b"], "span_mm": m["span_mm"]}
        mode = "first" if label == "first" else "guard"
        reader = Reader(cal, m["eligible_ms"], mode)
        go = r["go_frame"]
        fail(type(go) is int and 0 <= go <= 448 and 0 < len(r["samples"]) <= 25, "invalid camera clock")
        for sample in r["samples"]:
            pixels = bytes.fromhex(sample)
            fail(pixels.hex() == sample, "invalid sample encoding")
            reader.push(pixels)
        fail(reader.result and same_json(reader.result, r["event"]), "the event does not match these samples")
        latest = reader.result
        if film:
            fail(sha(film) == h, "recording changed")
            check = resolve(Reader(cal, m["eligible_ms"], mode), sample_file(film, go))
            fail(
                same_json(check, latest),
                "the second decoder disagrees. Recheck the view and do not apply any change",
            )
            fail(sha(film) == h, "recording changed during decode")
    first = "retry" not in obs
    expected = None if first or rapid(m, latest, first) else latest["ms"]
    fail(same_json(data["program_ms"], expected), "program differs from trigger")
    return latest, first


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dry-run", required=True, action="store_true")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--video", type=Path)
    g.add_argument("--record", type=Path, help="replay a browser decision from saved camera strips")
    p.add_argument("--verify-first", type=Path, help="verify the original first recording for --record")
    p.add_argument("--verify-retry", type=Path, help="verify the original retry recording for --record")
    g.add_argument("--rgb", action="store_true", help="read 320×180 RGB24 frames at 8 Hz from GO via stdin")
    p.add_argument(
        "--first", action="store_true", help="diagnose the failed start without issuing a timing change"
    )
    p.add_argument("--points", type=float, nargs=4, metavar=("AX", "AY", "BX", "BY"))
    p.add_argument("--go-frame", type=int, default=0)
    p.add_argument("--design", type=Path, help="require the exact starting file")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    m = integrity()
    if a.design:
        fail(sha(a.design) == m["design_sha256"], "unexpected design file")
    from preload import Reader

    event = None
    fail(a.record or not (a.verify_first or a.verify_retry), "film verification requires --record")
    if a.record:
        fail(not a.points and not a.first and not a.go_frame, "the record provides the camera settings")
        event, a.first = check_record(m, a.record, a.verify_first, a.verify_retry)
        if not a.json:
            print(
                "Both decoder decisions agree."
                if a.verify_first
                else "Replayed saved pixels only. Supply the original film paths to check identity and timing."
            )
    elif a.rgb or a.video:
        fail(a.points, "supply --points AX AY BX BY in the near wheel plane")
        fail(not a.rgb or a.go_frame == 0, "the raw pipe starts at GO")
        cal = {"a": a.points[:2], "b": a.points[2:], "span_mm": m["span_mm"]}
        reader = Reader(cal, m["eligible_ms"], "first" if a.first else "guard")
        stream = rgb(sys.stdin.buffer) if a.rgb else sample_file(a.video, a.go_frame)
        event = resolve(reader, stream)
        fail(event["reason"] != "incomplete", "missing frames, no change")
    else:
        fail(not a.points and not a.first and not a.go_frame, "choose a video or raw input")
    if a.json:
        print(
            json.dumps(
                {
                    "frame": m["frame"],
                    "dry_only": True,
                    "physical_pass": None,
                    "observation": event,
                    "program_ms": event["ms"]
                    if event and not a.first and not rapid(m, event, a.first)
                    else None,
                    **(
                        {"stop": "early arrival outside stock qualification"}
                        if rapid(m, event, a.first)
                        else {}
                    ),
                },
                sort_keys=True,
            )
        )
    else:
        show(m, event, a.first)


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        OSError,
        KeyError,
        IndexError,
        TypeError,
        OverflowError,
        subprocess.TimeoutExpired,
    ) as exc:
        raise SystemExit("STOP · " + str(exc)) from None
