"""Read one or two recorded hub views with a byte-matched 31-piece starting design."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from checks.motion.window_gate import TABLE, draft
from forge.assembly import sequence
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, digest, read, require, save, sha
from forge.package import inventory, table
from forge.repair.delta import hardware
from forge.repair.event import TEST, check_proof, guide
from forge.repair.kit import task
from forge.repair.landmark import Landmark
from forge.repair.restart import NOTICE, profiles
from forge.repair.retry_player import decide
from forge.repair.video import sample
from forge.tracker import red_track

VERSION = "recorded-hub-timing-1"


def settings(config):
    require(
        type(config) is dict
        and set(config) - {"watch"} == {"camera", "marker", "crest_mm", "landing_mm", "failed"}
        and type(config.get("watch", False)) is bool
        and config["marker"] == "axle_midpoint"
        and config["landing_mm"] == 352
        and config["failed"] is True,
        "confirm a failed start, hub midpoint, 352 mm landing, measured crest and camera",
    )
    require(type(config["camera"]) is dict, "missing camera calibration")
    sample([], config["camera"])
    require(float(8 * config["camera"]["go_s"]).is_integer(), "set GO to the nearest 125 ms")
    Landmark(104, config["crest_mm"])
    return config


def rule(frame, config):
    original = profiles()[frame]
    return {**original, "cutoff": 0} if config.get("watch") else original


def match(path):
    path = Path(path)
    if path.is_dir():
        path = path / "design.json"
    before = sha(path)
    matches = [k for k, v in read(TABLE).items() if v["3050"]["sha256"] == before and v["3050"]["passed"]]
    require(len(matches) == 1, "use a supported 3050/design.json from the timing kit")
    return matches[0]


def track(path, calibration, config, span):
    require(type(calibration) is dict, "use the separate retry camera settings")
    sample([], calibration)
    require(float(calibration["go_s"] * 8).is_integer(), "GO must fall on a 125 ms step")
    before = sha(path)
    pts = red_track(path)
    require(sha(path) == before, "recording changed during analysis")
    follower = Landmark(span, config["crest_mm"])
    xs = []
    sign = 1 if calibration["direction"] == "right" else -1
    for p in pts[round(8 * calibration["go_s"]) :]:
        x = (
            None
            if p is None
            else round(
                sign * (p[0] - 320 * calibration["origin_fraction"]) * 200 / calibration["pixels_per_m"]
            )
        )
        xs.append(x)
        if follower.push(x):
            break
    require(bool(xs), "GO lies beyond the clip")
    return {"sha256": before, "camera": calibration, "x": xs}


def review(frame, config, tracks, before, stock):
    profile = rule(frame, config)
    require(set(tracks) in ({"first"}, {"first", "retry"}) and match(before) == frame, "wrong recording set")
    require(tracks["first"]["camera"] == config["camera"], "first camera changed")
    for record in tracks.values():
        require(
            set(record) == {"x", "camera", "sha256"}
            and type(record["x"]) is list
            and record["x"]
            and all(x is None or type(x) is int for x in record["x"]),
            "unrecognized track data",
        )
        sample([], record["camera"])
        require(
            len(record["sha256"]) == 64 and all(c in "0123456789abcdef" for c in record["sha256"]),
            "bad clip digest",
        )
    if "retry" in tracks:
        require(tracks["retry"]["sha256"] != tracks["first"]["sha256"], "same recording used twice")
    result = decide(profile, config["crest_mm"], tracks["first"]["x"], tracks.get("retry", {}).get("x"))
    for k, v in tracks.items():
        require(result[k] and result[k]["frame"] + 1 == len(v["x"]), "unused or post-decision sample")
    return {
        **result,
        "source": "local video, unverified",
        "frame": frame,
        "original_sha256": sha(before),
        "inventory": stock,
        "config": config,
        "track_sha256": digest(tracks),
    }


def generate(folder, config, tracks, frame, stock):
    folder.mkdir(parents=True)
    _, before = draft(frame, 3050, folder)
    before = before.rename(folder / "before.json")
    available = task(stock)
    first = inspect(before, available)
    require(first["ok"] and not first["warnings"], "check installed inventory, starting parts and program")
    decision = review(frame, settings(config), tracks, before, stock)
    save(folder / "decision.json", decision)
    save(folder / "tracks.json", tracks)
    for k, row in tracks.items():
        (folder / (k + ".jsonl")).write_text(
            "".join(json.dumps({"frame": i, "x_5mm": x}) + "\n" for i, x in enumerate(row["x"]))
        )
    for notice in NOTICE:
        shutil.copyfile(ROOT / notice, folder / notice)
    table(folder / "inventory.csv", inventory(first, available))
    ms = decision["brake_ms"]
    message = [
        "# "
        + {
            "stop": "Stop",
            "patch": "Review a timer patch",
            "measure": "Measure the retry",
            "event": "Review this measured event",
        }[decision["action"]],
        "",
        "**Dry only. The recording's origin and the outcome are unverified.**",
        "",
        decision["why"],
        "",
        f"The {frame} ruler line is {decision['line_mm']} mm from the foot. Use the visible hub midpoint.",
        "",
    ]
    if ms:
        b, path = draft(frame, ms, folder)
        proof = read(TABLE)[frame][str(ms)]
        check_proof(str(ms), path, proof)
        require(hardware(read(before)) == hardware(read(path)), "mechanical change in timer proposal")
        current = inspect(path, available)
        require(
            current["ok"] and not current["warnings"] and current["bom"] == first["bom"],
            "stock or schedule mismatch",
        )
        steps = sequence(read(path), b.family, current)
        access = screen(path, steps)
        assembly = guide(read(path), steps, access, current["schedule"], label=frame)
        (folder / "ASSEMBLY.md").write_text(assembly)
        (folder / "TEST.md").write_text(TEST)
        save(folder / "reference.json", proof)
        save(folder / "assembly.json", steps)
        save(folder / "paths.json", access)
        save(folder / "program.json", current["schedule"])
        message.extend(
            [
                f"Keep every piece. Both L motors remain on channel 1 output A at level 6. The proposed brake changes from 3.05 s to {ms / 1000:.2f} s ({ms - 3050:+} ms). No print or new assembly is needed.",
                "",
                "Only the stock Ramp 1 crossing was qualified. Independently check stopping on the intended course. A measured event is specific to its own retry.",
            ]
        )
    else:
        message.append(
            "No target design or schedule issued. before.json records only the failed starting program."
        )
    (folder / "CHANGE.md").write_text("\n".join(message) + "\n")
    save(
        folder / "manifest.json",
        {"format": VERSION, "dry_only": True, "physical_pass": None, "files": contents(folder)},
    )
    return decision


def contents(home):
    return {p.name: sha(p) for p in home.iterdir() if p.name != "manifest.json"}


def run(dest, before, setup, video, retry=None, retry_camera=None, stock="upstream"):
    require(not dest.exists() and not dest.is_symlink(), "use a fresh destination")
    require((retry is None) == (retry_camera is None), "provide the retry and its own calibration together")
    frame = match(before)
    cfg = settings(setup)
    profile = rule(frame, cfg)
    tracks = {"first": track(video, cfg["camera"], cfg, profile["span_mm"])}
    if retry:
        require(
            decide(profile, cfg["crest_mm"], tracks["first"]["x"])["action"] == "measure",
            "no new observation requested",
        )
        tracks["retry"] = track(retry, retry_camera, cfg, profile["span_mm"])
    with tempfile.TemporaryDirectory() as d:
        temp = Path(d) / "result"
        answer = generate(temp, cfg, tracks, frame, stock)
        require(match(before) == frame, "source changed during measurement")
        shutil.copytree(temp, dest)
        require(contents(dest) == read(dest / "manifest.json")["files"], "output copy changed")
    return answer


def audit(home, video=None, retry=None):
    require(
        home.is_dir()
        and not home.is_symlink()
        and all(p.is_file() and not p.is_symlink() for p in home.iterdir()),
        "unexpected kit member",
    )
    original = read(home / "manifest.json")
    require(
        original == {"format": VERSION, "dry_only": True, "physical_pass": None, "files": contents(home)},
        "modified kit",
    )
    decision = read(home / "decision.json")
    tracks = read(home / "tracks.json")
    cfg = settings(decision["config"])
    frame = match(home / "before.json")
    require(not retry or video, "supply the first film too")
    if video:
        require(bool(retry) == ("retry" in tracks), "supply every original recording")
    for k, p in (("first", video), ("retry", retry)):
        if p:
            require(
                track(p, tracks[k]["camera"], cfg, profiles()[frame]["span_mm"]) == tracks[k],
                "camera evidence differs",
            )
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d) / "replayed"
        new = generate(tmp, cfg, tracks, frame, decision["inventory"])
        require(new == decision and read(tmp / "manifest.json") == original, "incorrect proposal or files")
    return decision
