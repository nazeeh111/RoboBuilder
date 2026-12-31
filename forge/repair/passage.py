"""Time an unmarked wheel at the landing. All readings and suggestions are local and dry."""

from __future__ import annotations

import itertools
import subprocess
from pathlib import Path

from forge.io import require, sha
from forge.repair.beam import LAST, Beam, sample
from forge.repair.mount import release, window
from forge.vision import decoder

SPAN = {"B88": 88, "D112": 112, "SF104": 104}
TWIN = ("D112", "SF104")


def validate(settings):
    require(
        type(settings) is dict and set(settings) == {"a", "b", "go_frame", "error_px"},
        "provide only the two points, GO frame and click uncertainty",
    )
    require(
        type(settings["go_frame"]) is int and 0 <= settings["go_frame"] <= 448,
        "GO must leave four seconds",
    )
    require(
        type(settings["error_px"]) is int and 0 <= settings["error_px"] <= 3,
        "use 0 to 3 pixels",
    )


def read_rgb(path, go):
    path = Path(path).resolve(strict=True)
    require(path.is_file() and path.suffix.lower() == ".mp4", "choose a local MP4")
    data = subprocess.run(
        [
            *decoder(),
            str(path),
            "-vf",
            "fps=8,scale=320:180:flags=area:force_original_aspect_ratio=decrease,crop=320:180,format=rgb24",
            "-frames:v",
            "481",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "-",
        ],
        check=False,
        capture_output=True,
        timeout=100,
    )
    size = 320 * 180 * 3
    n, left = divmod(len(data.stdout), size)
    require(
        data.returncode == 0 and not left and go + LAST + 1 <= n <= 480,
        "use a 16∶9 clip up to 60 seconds with 4 seconds from GO",
    )
    return [memoryview(data.stdout)[i * size : (i + 1) * size] for i in range(go, go + LAST + 1)]


def grids(settings, frame, small):
    validate(settings)
    require(frame in SPAN and (not small or frame in TWIN), "unexpected frame or tyre")
    window({"a": settings["a"], "b": settings["b"], "span_mm": SPAN[frame]}, small)
    p = settings["error_px"]
    values = (0, -p, p) if p else (0,)
    for da, db, dy in itertools.product(values, repeat=3):
        a, b = settings["a"], settings["b"]
        cal = {
            "a": [a[0] + da, a[1] + dy],
            "b": [b[0] + db, b[1] + dy],
            "span_mm": SPAN[frame],
        }
        try:
            w = window(cal, small)
        except ValueError:
            w = None
        yield [da, db, dy], w


def one(samples, small):
    c = Beam()
    for patch in samples:
        if c.push(patch) is not None:
            break
    e = c.result or {"frame": c.frame, "reason": "incomplete"}
    return {"frame": e["frame"], "reason": e["reason"], "ms": release(e, small)}


def response(frame, small, e):
    if e["reason"] == "crossing" and e["ms"] is not None:
        return ("time", e["ms"])
    if e["reason"] == "timeout" and frame in TWIN and not small:
        return ("inspect", None)
    return ("stop", None)


def analyze(frames, settings, frame, small=False):
    trials = []
    for offset, coords in grids(settings, frame, small):
        if coords is None:
            trials.append({"offset": offset, "invalid": True})
            continue
        client = Beam()
        patches = []
        for im in frames:
            values = sample(im, coords)
            patches.append(values)
            if client.push(values) is not None:
                break
        event = one(patches, small)
        trials.append(
            {
                "offset": offset,
                "event": event,
                "votes": client.levels,
                "patches": patches,
            }
        )
    return resolve(settings, frame, small, trials)


def resolve(settings, frame, small, trials):
    require(trials and "invalid" not in trials[0], "invalid nominal view")
    actions = []
    for entry, (offset, coords) in zip(trials, grids(settings, frame, small), strict=True):
        require(entry["offset"] == offset, "changed uncertainty test")
        if coords is None:
            require(entry == {"offset": offset, "invalid": True}, "invalid edge accepted")
            actions.append(("outside", None))
            continue
        e = one(entry["patches"], small)
        client = Beam()
        for v in entry["patches"]:
            client.push(v)
        require(
            len(entry["patches"]) == e["frame"] + 1
            and e == entry["event"]
            and client.levels == entry["votes"],
            "changed event or unused samples",
        )
        actions.append(response(frame, small, e))
    original = actions[0]
    changed = [t["offset"] for t, a in zip(trials, actions, strict=True) if a != original]
    names = ("start", "end", "height")
    stable = []
    if changed:
        for size in range(1, 4):
            for group in itertools.combinations(range(3), size):
                if all(any(offset[i] != 0 for i in group) for offset in changed):
                    stable.append([names[i] for i in group])
            if stable:
                break
    return {
        "frame": frame,
        "small": small,
        "settings": settings,
        "trials": trials,
        "nominal": trials[0]["event"],
        "status": original[0] if not changed else "remeasure",
        "ms": original[1] if not changed else None,
        "sensitive": len(changed),
        "recheck": stable,
        "options_ms": sorted({t for _, t in actions if t is not None}),
    }


def capture(path, settings, frame, small=False):
    validate(settings)
    start = sha(path)
    result = analyze(read_rgb(path, settings["go_frame"]), settings, frame, small)
    require(sha(path) == start, "recording changed")
    return {**result, "sha256": start}
