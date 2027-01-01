"""Produce and recheck only public, dry-run repair downloads. Works offline in a full clone."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import tempfile
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from checks.motion import approach_view, timing_audit
from checks.motion.after import TABLES
from forge.io import ROOT, digest, read, require, sha
from forge.repair import event, handoff, passage_pack, preload_pack, restart, studio
from forge.repair.chassis import HERE
from forge.repair.video import decode

DESK = "RepairDesk.zip"
BRAKE = "CameraBrake.zip"
JOINT = "Joint-K88.zip"
DATA = "MotionStudy.zip"
RESTART = "Restart.zip"
LANDING = "LandingB88.zip"
FIXED = "P88Fixed.zip"
PRELOAD = ("P88.zip", "P96.zip", "V88.zip", "V96.zip")
FILES = (BRAKE, JOINT, DATA, DESK, RESTART, LANDING, FIXED, *PRELOAD)
EXTRA = ("landmark.csv", "landmark.json", "window.csv", "window.json", *TABLES)
SCORES = ("attempts.csv", "scores.json", "braking.json", "streaming.json")
DEFAULT = ROOT / "builds/repair"
INTRO = """# Motion study · separate simulation and historical image checks

This archive contains measured outcomes for evaluation. Keep it outside
the controller. No new physical trial or original physical recording is included.
The two return-gallery files describe measurement coverage and errors on
historical imagery only. Keep them separate from simulated results.
For experiment plans, source code and interpretation see
https://github.com/nazeeh111/RoboBuilder/tree/main/study/motion

Open Approach.html to watch the V drives. Scrub two films at a time.
Select any of the 92 failures to inspect actual brake times. The
striped segment counts additional simulated holds with files that
failed the fixed-program stock test. Those times are absent from
the build kits. The later 2.70 s diagnostic is separate.

Open TimingAudit.html in a browser. It runs offline. Start with the two
clocks on P88. Compare the 3.05 s request to the time the brake actually
arrived. Select No time held for the 12 remaining failures. The interactive
view covers all 190 case and program combinations and displays a question
mark wherever the solver failed. See unused.csv, prefix-results.json and
early-results.json for the post-score diagnostics.

- attempts.csv has one row per case and method. Always compare methods
  within a study. Several studies reuse first starts. Never pool these rows
  as independent experiments. Group repeats by the cluster column.
- scores.json gives totals, paired uncertainty and slices. A rescue means
  that the first try failed and the single permitted retry succeeded.
  A hardware change consumes a fresh assembly. A timer change does not.
  The camera study accepts some unqualified failed inputs for diagnosis.
  Every proposed target must pass the original stock check.
- braking.json compares the axle-camera event against four timers.
  The reduced and full-body solvers have different support tests.
- streaming.json covers the separate online RGB test. The illustrative
  3.85 s film differs from the separate 3.05 s paired control.
- expected.json contains the original CSV byte digest and the digests of
  the canonical, sorted JSON objects. Use checks.motion.replay to regenerate
  the tables and validate them against the deposited decisions.

The landmark and window tables cover the separate RGB restart experiments.
Their 128 and 144 first starts have their own controls. Never pool them
with attempts.csv. Window compares a repeated timer, a timer inferred
from the first film, two versions of a camera brake and a rule that
selects whether to measure again. See study/motion/WINDOW.md for costs.

- locate compares two one-way readers from the same clicks. The
  historical references are approximate visual annotations. Count
  wrong pairs alongside extra coverage.
- approach compares two camera menus, a repeat, a fixed earlier brake
  and direct video correction. Tick checks the remaining 50 ms step.
- slope and clock compare measured drawings, fixed times and camera
  decisions. clock-retro revisits the slope starts. clock-retry uses new
  draws. Timers that win on another ramp can fail the original screen.
- return-sim and return-gallery compare tracking with one or two
  manually placed anchors. The physical measurements are image positions.
- beam compares arrival from a tyre silhouette, a dot, and fixed times.
- mount scores the wheel exchange on both original and secondary endpoints.
- rise uses the new endpoint on new settings. It includes the cost of a
  ruler and every lost rescue, including decisions to withhold a trial.
- preload gives the camera an installed brake and permits only earlier
  stock-screened times. The extra margin is a separate diagnostic.
- commission compares every layout and brake in six new settings per
  drawing. The original decisions use three earlier checks per option.
  Count only the issued layout and program for the selected score.
  The drawing with no issued plan stays in the assignment total.

These are different experiments. In each, use the plan, the corresponding
JSON summary and the per-method CSV together. See the linked repository for
source files, run receipts, sample definitions and limitations.
"""


def archive(path, files):
    with ZipFile(path, "x") as z:
        for k, v in sorted(files.items()):
            t = ZipInfo(k, (2026, 1, 1, 0, 0, 0))
            t.external_attr = 0o100644 << 16
            z.writestr(t, v, compress_type=ZIP_DEFLATED, compresslevel=9)


def listed(folder):
    return "".join(sha(folder / f) + "  " + f + "\n" for f in sorted(FILES))


def licenses():
    return {k: (ROOT / k).read_bytes() for k in studio.NOTICE}


def unpack(path):
    # Reject extra names, traversal, hidden files and links before copying to scratch.
    with ZipFile(path) as z:
        names = z.namelist()
        require(
            len(names) == len(set(names))
            and len(names) < 256
            and all(
                re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_-][A-Za-z0-9_.-]*)*", n)
                for n in names
            ),
            "unsafe or duplicate member",
        )
        require(
            all(i.external_attr >> 16 == 0o100644 and i.file_size < 18000000 for i in z.infolist())
            and sum(i.file_size for i in z.infolist()) < 32000000,
            "non-file or oversized archive",
        )
        files = {n: z.read(n) for n in names}
    for name, buf in files.items():
        if name.endswith(".mp4"):
            require(name == "first-SIM.mp4", "unexpected media")
        require(
            not re.search(rb"/(?:Users|home|private)/|x-access-token[:]|BEGIN (?:[A-Z]+ )?PRIVATE KEY", buf),
            "unexpected local material in " + name,
        )
    return files


def verify_study(files):
    required = {
        **licenses(),
        "README.md": INTRO.encode(),
        "expected.json": (HERE / "expected.json").read_bytes(),
        **{k: (HERE / k).read_bytes() for k in EXTRA},
        timing_audit.NAME: timing_audit.html().encode(),
        approach_view.NAME: approach_view.html().encode(),
        "OFL.txt": (studio.VIEWER / "fonts/OFL.txt").read_bytes(),
    }
    require(
        set(files) == set(required) | set(SCORES) and all(files[k] == v for k, v in required.items()),
        "incorrect study contents",
    )
    for key, expected in read(HERE / "expected.json").items():
        actual = (
            hashlib.sha256(files[key]).hexdigest()
            if key.endswith(".csv")
            else digest(json.loads(files[key + ".json"]))
        )
        require(actual == expected, "incorrect " + key)


def embedded(html, key):
    prefix = '<script type="application/json" id="' + key + '">'
    require(html.count(prefix) == 1, "missing " + key)
    return json.loads(html.split(prefix, 1)[1].split("</script>", 1)[0])


def verify_desk(files, brakes, stage, restart_path):
    required = {**licenses(), "OFL.txt": (studio.VIEWER / "fonts/OFL.txt").read_bytes()}
    require(
        files.keys() == required.keys() | {"index.html"} and all(files[k] == v for k, v in required.items()),
        "incorrect notices",
    )
    html = files["index.html"].decode()
    db, lab = (embedded(html, k) for k in ("data", "brakedata"))
    more = embedded(html, "moredata")
    expected_more = studio.extras(restart_path)
    require(more == expected_more, "timing kit or unmarked video differs")
    require(html == studio.html_file(db, lab=lab, more=expected_more), "page differs from source")
    require([r["name"] for r in db["examples"]] == read(HERE / "desk.json"), "unexpected video")
    for c in db["examples"]:
        key, draw, _, record, failed = handoff.example(c["name"])
        require(
            failed
            and set(c) == {"name", "video", "setup", "drawing", "x"}
            and c["setup"]["first"] == key
            and c["drawing"] == json.loads(json.dumps(studio.drawing_data(draw)))
            and c["x"] == record["decoded"],
            "inconsistent first evidence",
        )
        video = stage / "recording.mp4"
        video.write_bytes(base64.b64decode(c["video"], validate=True))
        track = decode(video, c["setup"]["camera"])
        require(not track.flags and list(track.x) == c["x"], "desk movie differs from evidence")
    # Regenerate inputs from the public catalogue. Never import attempt or retry labels.
    assets = studio.assets()
    for name in assets:
        require(digest(db[name]) == digest(assets[name]), "different desk " + name)
    require(
        db.keys() == assets.keys() | {"examples", "licenses"}
        and db["licenses"] == {k: v.decode() for k, v in licenses().items()},
        "unapproved payload",
    )
    require(
        set(lab) == {"zip", "clips", "video", "counts"} and lab["clips"] == event.clips(),
        "incorrect optical examples",
    )
    require(
        unpack(BytesIO(base64.b64decode(lab["zip"], validate=True))) == brakes,
        "different controller in the desk",
    )
    require(
        lab["counts"]
        == [["Full Ramp 1", 12, 9, 12], ["Reduced short deck", 48, 13, 38], ["Online RGB", 16, 11, 16]],
        "different comparison",
    )
    require(
        set(lab["video"]) == {"nominal", "timer"}
        and all(
            base64.b64decode(v, validate=True) == (HERE / (k + "-SIM.mp4")).read_bytes()
            for k, v in lab["video"].items()
        ),
        "different simultaneous example",
    )
    print(
        "OFFLINE DESK",
        len(db["frames"]),
        "layouts",
        len(db["programs"]),
        "keys",
        len(db["examples"]),
        "examples",
        flush=True,
    )


def check(folder=DEFAULT):
    require(
        {p.name for p in folder.iterdir() if p.name != ".DS_Store"} == set(FILES) | {"SHA256SUMS"},
        "extra or missing download",
    )
    require(all(not p.is_symlink() for p in folder.iterdir()), "unexpected linked archive")
    require((folder / "SHA256SUMS").read_text() == listed(folder), "changed repair archive")
    verify_study(unpack(folder / DATA))
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        brakes = unpack(folder / BRAKE)
        for name, contents in (
            (BRAKE, brakes),
            (JOINT, unpack(folder / JOINT)),
            (RESTART, unpack(folder / RESTART)),
            (LANDING, unpack(folder / LANDING)),
            (FIXED, unpack(folder / FIXED)),
            *((key, unpack(folder / key)) for key in PRELOAD),
        ):
            home = work / name
            for k, v in contents.items():
                p = home / k
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(v)
            if name == BRAKE:
                meta = event.verify(home)
                require(
                    set(meta["branches_ms"]) == set(event.SLOTS)
                    and meta["dry_only"]
                    and "observation.json" not in contents,
                    "unverified controller",
                )
            elif name == FIXED:
                from checks.motion.commission_screen import TASK
                from forge.repair.commission_pack import fixed

                expected = work / "fixed"
                fixed(expected, "P88", 2750, read(TASK))
                require(
                    contents
                    == {
                        str(f.relative_to(expected)): f.read_bytes()
                        for f in expected.rglob("*")
                        if f.is_file()
                    },
                    "different fixed design",
                )
            elif name in PRELOAD:
                require(preload_pack.audit(home)["frame"] + ".zip" == name, "wrong preloaded package")
            elif name == LANDING:
                launch = passage_pack.demo_inputs("launch")[0]
                watch = passage_pack.demo_inputs("watch")[0]
                d = passage_pack.audit(home, launch, watch)
                require(
                    d["action"] == "patch" and d["ms"] == 2750 and d["stock_holds"] == 3, "wrong wheel change"
                )
            elif name == RESTART:
                require(restart.test(home)["dry_only"], "unverified timing package")
            else:
                decision = handoff.audit(home)
                require(
                    decision["chosen"] == "K88-large-1"
                    and decision["first"] == "K88-small-1"
                    and read(home / "after/manifest.json")["dry_only"]
                    and read(home / "observation.json")["capture"]["source"] == "synthetic",
                    "unverified change",
                )
            print("CHECKED", name, len(contents), "members", flush=True)
        verify_desk(unpack(folder / DESK), brakes, work, folder / RESTART)
    print("VERIFIED DOWNLOADS", folder, flush=True)


def build(folder):
    from checks.motion.replay import run

    require(not folder.exists() and not folder.is_symlink(), "use a new output directory")
    target = folder / "archives"
    target.mkdir(parents=True)
    event.build(folder / "CameraBrake", target / BRAKE)
    restart.build(folder / "Restart", target / RESTART)
    for key in PRELOAD:
        frame = Path(key).stem
        preload_pack.build(folder / frame, frame, archive=target / key)
    from checks.motion.commission_screen import TASK
    from forge.repair.commission_pack import fixed

    simple = folder / "P88Fixed"
    fixed(simple, "P88", 2750, read(TASK))
    passage_pack.export(simple, target / FIXED)
    landing = folder / "LandingB88"
    passage_pack.example(landing)
    passage_pack.export(landing, target / LANDING)
    robot = folder / "Joint-K88"
    handoff.run(robot, case="joint/00/283/K88")
    archive(target / JOINT, {k: (robot / k).read_bytes() for k in [*handoff.members(robot), "receipt.json"]})
    scores = folder / "study"
    run(scores, fast=True)
    archive(
        target / DATA,
        {
            **licenses(),
            "README.md": INTRO.encode(),
            "expected.json": (HERE / "expected.json").read_bytes(),
            **{k: (scores / k).read_bytes() for k in (*SCORES, *EXTRA)},
            timing_audit.NAME: timing_audit.html().encode(),
            approach_view.NAME: approach_view.html().encode(),
            "OFL.txt": (studio.VIEWER / "fonts/OFL.txt").read_bytes(),
        },
    )
    data = studio.payload(read(HERE / "desk.json"))
    studio.publish(data, folder / "Desk/index.html", target / DESK, more=studio.extras(target / RESTART))
    (target / "SHA256SUMS").write_text(listed(target))
    check(target)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--build", type=Path, help="regenerate downloads into a fresh folder")
    group.add_argument("--check", type=Path, default=DEFAULT, help="validate existing downloads")
    args = p.parse_args()
    if args.build:
        build(args.build)
    else:
        check(args.check)
