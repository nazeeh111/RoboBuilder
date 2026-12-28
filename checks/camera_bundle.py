"""Verify the original pinned simulation artifact and materialize only marked synthetic files."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = "f602440c50d3e256ba773d7beb9ef05572d708c00a2a1a11339661dee1366afc"
PROGRAMS = {
    "first": "f97332b3dfeb1e12da8de463a437b26e8d1961fa761c7c54e83ffb27a35e5ad3",
    "next": "1da71faf124d01f3e4bdcae5bd64a9888b39913e38507293d9cdb8b7e5e3dd75",
}
DEST = ROOT / "study/harness"
CAMERAS = ("follow", "overview")
SCENES = ("nominal", "stress")
NAMES = {f"{key}-{scene}-{angle}-SIM.mp4" for key in PROGRAMS for scene in SCENES for angle in CAMERAS}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(value):
    return hashlib.sha256(value).hexdigest()


def inspect(files):
    require(set(files) == NAMES | {"results.json"}, "unexpected media")
    report = json.loads(files["results.json"])
    require(report["physical_trials"] == 0 and report["engine"] == "3.12.0", "unexpected scope")
    require(report["upstream"] == "5d8ebfc07a7e99ed870d1777f53cd2ef59fec84a", "unexpected source")
    require(
        report["params_sha256"] == sha((ROOT / "robobuilder/sim/params/learned.json").read_bytes()),
        "changed simulator",
    )
    require(report["intervention"] == {"RB_SUPPLY_SCALE": "1.11", "RB_SETTLE_DELTA": "0.10"}, "changed probe")
    require(
        all(
            p not in files["results.json"]
            for p in (b"://", b"/home/", b"/Users/", b"ghp_", b"BEGIN PRIVATE KEY")
        ),
        "not a numerical report",
    )
    for key, program in PROGRAMS.items():
        for phase in ("planar", *SCENES):
            require(report[phase][key]["design_sha256"] == program, "unmatched program")
        entry = report["nominal"][key]
        require(
            entry["sims_charged"] == 1
            and entry["commands"] == ["read_doc", "budget", "validate", "simulate", "submit", "budget"],
            "incomplete harness sequence",
        )
        require(
            {n["nudge"] for n in entry["nudges"] if n["passed"]} == {"offset_1mm", "commands_50ms_late"},
            "missing original submission checks",
        )
        for scene in SCENES:
            for angle in CAMERAS:
                meta = report[scene][key]["views"][angle]
                file = f"{key}-{scene}-{angle}-SIM.mp4"
                clip = files[file]
                require(
                    meta["file"] == file and sha(clip) == meta["sha256"] and meta["bytes"] == len(clip),
                    "camera mismatch",
                )
                require(
                    clip[4:8] == b"ftyp" and b"RoboBuilder synthetic test fixture v1" in clip[:65536],
                    "missing origin marker",
                )
    return report


def materialize(archive, out):
    require(sha(archive.read_bytes()) == BUNDLE, "unverified artifact")
    with ZipFile(archive) as z:
        require(
            len(z.namelist()) == 9 and all(f.file_size < 4_000_000 for f in z.infolist()), "unexpected files"
        )
        files = {key: z.read(key) for key in z.namelist()}
    inspect(files)
    out.mkdir(parents=True, exist_ok=False)
    for key, content in files.items():
        with (out / key).open("xb") as f:
            f.write(content)


if __name__ == "__main__":
    cmd = argparse.ArgumentParser()
    cmd.add_argument("archive", type=Path, nargs="?")
    cmd.add_argument("--out", type=Path, default=DEST)
    args = cmd.parse_args()
    if args.archive:
        materialize(args.archive, args.out)
    record = inspect({k: (args.out / k).read_bytes() for k in NAMES | {"results.json"}})
    for k in PROGRAMS:
        print(k, record["nominal"][k]["plain_time_s"], record["stress"][k]["crossed"])
