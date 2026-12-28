"""Pair the official cameras with the exact C++ lab programs that produced the timing edit."""

from __future__ import annotations

import json
import shutil
from base64 import b64encode
from pathlib import Path

from .io import ROOT, STUDY, digest, read, require, sha
from .lab import MARK

SOURCE = STUDY / "harness"
PIN = "366b814b904b1c1475c519607ed6a60ca42e599fc26c048eaaeb8120f9200120"


def records(workbench):
    data = read(SOURCE / "results.json")
    require(digest(data) == PIN, "unexpected simulation record")
    names = ["results.json"]
    programs = {}
    for key in ("first", "next"):
        lab = workbench / "lab/overrun" / key
        value = sha(lab / "design.json")
        require(data["planar"][key]["design_sha256"] == value, "C++ demo changed")
        programs[key] = read(lab / "program.json")["ir"]
        for scene in ("nominal", "stress"):
            require(data[scene][key]["design_sha256"] == value, "different program")
            for angle in ("follow", "overview"):
                view = data[scene][key]["views"][angle]
                file = view["file"]
                require(file == f"{key}-{scene}-{angle}-SIM.mp4", "unexpected view")
                require(
                    sha(SOURCE / file) == view["sha256"]
                    and MARK.encode() in (SOURCE / file).read_bytes()[:65536],
                    "simulator export changed",
                )
                names.append(file)
    require(
        [r["t"] for r in programs["first"]] == [0, 2.24, 3.03]
        and [r["t"] for r in programs["next"]] == [0, 2.49],
        "schedule mismatch",
    )
    data.update(
        programs=programs,
        settle=0.5,
        finding={
            "title": "Crossing and stopping are different tests",
            "text": "With extra supply and delay, both programs crossed at 2.09 s. The original’s front wheels went over the edge. Its clip ends before the brake is logged. The revision brakes at 2.62 s in the log and stays on the deck through the end of the run. Physical stopping remains untested.",
        },
    )
    return data, names


def html(data):
    assets = ROOT / "forge/viewer"
    page = (assets / "comparison.html").read_text()
    page = page.replace("@FONT@", b64encode((assets / "fonts/PlexSans.ttf").read_bytes()).decode())
    page = page.replace("@OFL@", (assets / "fonts/OFL.txt").read_text())
    return page.replace(
        "@DATA@",
        json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c"),
    )


def verify(workbench):
    root = Path(workbench)
    data, names = records(root)
    target = root / "cameras"
    for k in names:
        require(sha(target / k) == sha(SOURCE / k), "changed simulated camera or metadata")
    require((target / "index.html").read_text() == html(data), "unverified synchronized player")
    return [*names, "index.html"]


def export(workbench):
    root = Path(workbench)
    target = root / "cameras"
    data, names = records(root)
    if target.exists():
        verify(root)
        return
    target.mkdir()
    for file in names:
        shutil.copyfile(SOURCE / file, target / file)
    (target / "index.html").write_text(html(data))
