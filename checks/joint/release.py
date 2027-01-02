"""Build one offline lab. Never copy raw third-party media or any unstaged solution."""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

from checks.joint.show import APP, DIR, FONTS, HERE, data, page
from forge.io import ROOT, encode, read, require
from forge.joint.package import binary, render, write


def physical():
    rows = []
    with ZipFile(HERE / "Predictions.zip") as z:
        for stage in ("transfer", "last"):
            changes = csv.DictReader(io.StringIO(z.read(stage + "/changes.csv").decode()))
            rows.extend(r for r in changes if r["method"] == "transport" and r["mode"] == "same")
    require(len(rows) == len({r["record"] for r in rows}) == 179, "incorrect evidence selection")
    rows.sort(
        key=lambda r: (
            r["setup"] != "MD3-150-0257" or not (float(r["forecast_deg"]) <= 5 < float(r["real_deg"])),
            r["setup"],
            r["motion"],
            float(r["kp"]),
        )
    )
    require(float(rows[0]["forecast_deg"]) <= 5 < float(rows[0]["real_deg"]), "opening false pass missing")
    raw = (
        (APP / "recorded.html")
        .read_text()
        .replace("__RECORDS__", encode(rows).decode().replace("<", r"\u003c"))
    )
    return raw.replace("__FONTS__", "".join(re.findall(r"@font-face\{.*?\}", page({}))))


def kit(name, destination):
    request = {
        "threads": 1,
        "resolution_deg": 0.23,
        "kind": "provided CSV",
        "query": True,
        "rate_tolerance_pct": 7.0,
        "gauge": None if name == "lift" else {"angle_deg": 65.0, "Nm": 0.085714},
    }
    payload = {
        "Request.json": binary(request),
        "Task.json": binary(read(DIR / f"{name}.json")),
        "Observation.csv": (DIR / "stall.csv").read_bytes(),
    }
    result = render(payload)
    expected = (
        read(HERE / "cell.json")["lift"]["programs"]["0.2"]
        if name == "lift"
        else read(HERE / "twins.json")["after"]
    )
    actual = json.loads(result["Motor.json"])

    require(
        actual["eyes"] == expected["eyes"]
        and all(np.allclose(actual[k], expected[k], atol=1e-7, rtol=0.0) for k in actual if k != "eyes"),
        "different released design",
    )
    write(result, destination)


def release(folder, archive):
    require(
        not folder.exists() and not archive.exists() and folder.resolve() not in archive.resolve().parents,
        "new destinations required",
    )
    folder.mkdir(parents=True)
    for name in ("lift", "press"):
        kit(name, folder / name)
    (folder / "index.html").write_text(page(data()))
    (folder / "physical.html").write_text(physical())
    (folder / "Recorded.md").write_bytes((HERE / "RECORDED.md").read_bytes())
    (folder / "Simulated.md").write_bytes((HERE / "RESULTS.md").read_bytes())
    (folder / "Redesign.md").write_bytes((HERE / "FINAL.md").read_bytes())
    (folder / "Release.md").write_bytes((HERE / "RELEASE.md").read_bytes())
    (folder / "OFL.txt").write_bytes((FONTS / "OFL.txt").read_bytes())
    (folder / "LICENCE.txt").write_bytes((ROOT / "LICENSE").read_bytes())
    (folder / "Stall.mp4").write_bytes((DIR / "lift.mp4").read_bytes())
    (folder / "Camera.json").write_bytes((DIR / "camera.json").read_bytes())
    (folder / "Read me.txt").write_text("""RoboBuilder
Open index.html in a browser. No server, installation or network needed.

Choose Same reading. Test one spring against late contact. Reveal the result,
then compare two springs on the identical workpiece. Scrub or play the motion.
The first two tabs replay the original search. The last tests the revision.

Open physical.html for 179 historical servo changes. Source researchers ran
these experiments. No generated mechanism or command was tested on hardware.
Recorded.md, Release.md, Redesign.md and Simulated.md are report copies.
Their cross-references resolve in the source repository.

lift/Start.md covers the single-spring lift. press/Start.md covers the
reviewed two-spring option at 65 degrees and 0.085714 N m.
Open Templates.pdf for full-size centre locations. Never use these files
as authorization to operate a motor or put structural parts into service.

Stall.mp4 is our rendered Box2D motion. The kits use the noisy simulated log,
not a fit to the separately provided camera file. Re-run the CLI on either
source from https://github.com/nazeeh111/RoboBuilder
""")
    archive.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive, "x") as z:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                z.writestr(
                    ZipInfo(f.relative_to(folder).as_posix()),
                    f.read_bytes(),
                    compress_type=ZIP_DEFLATED,
                    compresslevel=9,
                )
    print("Verified both filed hardware and control choices", archive)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "out/JointLab")
    p.add_argument("--zip", type=Path, default=ROOT / "out/JointLab.zip")
    a = p.parse_args()
    release(a.out, a.zip)
