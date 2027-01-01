"""Build the single-file, entirely local video repair desk from public specifications."""

from __future__ import annotations

import argparse
import html
import json
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from forge.assembly import sequence
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, digest, read, require, save, sha
from forge.package import CATALOG
from forge.repair.board import Board, elevation
from forge.repair.chassis import HERE
from forge.repair.engine import library, shape_check
from forge.repair.geometry import Profile
from forge.repair.guard import stopping
from forge.repair.handoff import recipe, simulated
from forge.repair.kit import construct, lookup, task
from forge.viewer_export import VIEWER, encoded, mesh
from robobuilder.core.design import Design, place
from robobuilder.real import schedule

ART = VIEWER / "repair"
GROUPS = ("ridge", "new", "wheel", "compact", "field")
NOTICE = ("LICENSE", "LICENSE-DATA", "LICENSE-BSD", "NOTICE.md")


def drawing_data(d):
    if isinstance(d, Board):
        instrument = elevation(d)
        points = d.points
    elif isinstance(d, Profile):
        instrument = {"surface": d.surface, "dimension": d.dimension, "landing_mm": d.landing_mm}
        points = d.nodes
    else:
        instrument = {"surface": d.surface, "landing_mm": d.landing_mm}
        points = [(0, 0), d.crest] if d.surface == "ramp" else [a for a, _ in d.paths()[1:-1]] + [d.crest]
    return {**instrument, "points": points, "bumps": d.ridges}


def public_model(group):
    menu, scenarios = library(group)
    if group in ("new", "ridge"):
        scenarios = {s: [{"forecasts": t["forecasts"]} for t in rows] for s, rows in scenarios.items()}
    trials = ("ridge",) if group == "ridge" else ("F104", "R104", "M112") if group == "new" else ()
    times = [
        t for g in trials for t, v in read(HERE / (g + "-edits.json"))["verdicts"].items() if v["passed"]
    ]
    fit = read(HERE / "fit.json")
    return {
        "group": group,
        "model": scenarios,
        "menu": {key: {k: v for k, v in row.items() if k != "course"} for key, row in menu.items()},
        "fit": {k: fit[k] for k in ("width", "distance_limit", "tolerance", "rebuild_floor", "patch_floor")},
        "times": sorted(times),
    }


def build_frame(key, path, build, hardware, complete):
    structure = read(path)
    stats = inspect(path, task())
    require(stats["ok"] and not stats["warnings"], "invalid frame")
    steps = sequence(structure, build.family, stats)
    insertions = screen(path, steps)
    moved = place(Design.load(str(path)))
    parts = []
    for part in structure["parts"]:
        pid = part["part"]
        if pid not in hardware:
            hardware[pid] = mesh(pid)
        obj = moved[part["name"]]
        parts.append(
            {
                "name": part["name"],
                "id": pid,
                "xyz": obj.p.tolist(),
                "R": obj.R.flatten().round(8).tolist(),
                "kind": obj.bp.kind,
                "yaw": part.get("yaw_deg", 0),
                "spin": part.get("spin_deg", 0),
            }
        )
    require(sum(stats["bom"].values()) == len(parts), "part count mismatch")
    return {
        "parts": parts,
        "steps": steps,
        "insertions": insertions["placements"],
        "access": insertions["scope"],
        "bill": stats["bom"],
        "section": shape_check(key),
        "type": build.family,
        "mass": round(1000 * complete["model"]["mass"], 2),
        "span": build.wheelbase_mm,
    }


def assets(groups=GROUPS):
    """No test camera data, retry outcomes, logs or solver settings in the controller."""
    libs = {g: public_model(g) for g in groups}
    hardware, frames, programs, signatures = {}, {}, {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        for group, lib in libs.items():
            for token in [*lib["menu"], *lib["times"]]:
                item = lib["menu"][token.split("@")[0]]
                chassis = item["chassis"]
                build, path = construct(token, Path(tmp) / token)
                if group in ("compact", "field") and not item.get("approved", True):
                    from forge.repair import compact, field

                    result = (field if group == "field" else compact).reference(token, path)
                    require(not result["passed"] and "-small-" in token, "unexpected rejection")
                else:
                    result = lookup(token, path)
                if chassis not in frames:
                    frames[chassis] = build_frame(token, path, build, hardware, item)
                typed = read(path)
                signature = digest(typed["parts"])
                require(signatures.setdefault(chassis, signature) == signature, "wrong layout")
                timeline = schedule(str(path), "ramp", 1)
                require(
                    timeline["ir"][-1]["t"] == typed["motor_program"][-1]["t"]
                    and typed["motor_program"][-1]["level"] == "brake",
                    "unreachable brake",
                )
                programs[token] = {
                    "chassis": chassis,
                    "group": group,
                    "design": path.read_text(),
                    "sha256": sha(path),
                    "time": typed["motor_program"][-1]["t"],
                    "gap": item["gap"],
                    "program": typed["motor_program"],
                    "schedule": timeline,
                    "reference": result["verification"],
                    "approved": result["passed"],
                }
            print("QUALIFIED", group, len(lib["menu"]), len(lib["times"]), flush=True)
    catalog = read(CATALOG)["parts"]
    stock = task()["inventory"]
    ids = sorted({k for r in frames.values() for k in r["bill"]})
    return {
        "libs": libs,
        "stops": {k: stopping(k, v["sha256"]) for k, v in programs.items() if v["approved"]},
        "hardware": hardware,
        "frames": frames,
        "programs": programs,
        "stock": {k: stock[k] for k in ids},
        "partName": {k: catalog[k]["name"] for k in ids},
    }


def examples(cases, folder):
    results = []
    for i, case in enumerate(cases):
        loc = folder / str(i)
        key, draw, obs, source = simulated(case, loc)
        require(source["failed"] and not obs.flags, "choose an observed failure with a clear view")
        results.append(
            {
                "name": case,
                "video": encoded((loc / "first-SIM.mp4").read_bytes()),
                "setup": recipe(key, draw, source),
                "drawing": drawing_data(draw),
                "x": list(obs.x),
            }
        )
    return results


def payload(cases, groups=GROUPS):
    bundle = assets(groups)
    with tempfile.TemporaryDirectory() as tmp:
        bundle["examples"] = examples(cases, Path(tmp))
    bundle["licenses"] = {k: (ROOT / k).read_text() for k in NOTICE}
    return bundle


def brake_data():
    from checks.motion.stop_report import result
    from forge.repair.event import build, clips

    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        path = home / "CameraBrake.zip"
        build(home / "CameraBrake", path)
        results = result(home / "qualification")
        from checks.motion.stream_check import audit

        stream = audit()
        return {
            "clips": clips(),
            "zip": encoded(path.read_bytes()),
            "video": {k: encoded((HERE / (k + "-SIM.mp4")).read_bytes()) for k in ("nominal", "timer")},
            "counts": [
                [label, p["counts"]["settings"], p["fresh"]["3050"]["won"], p["fresh"]["event"]["won"]]
                for label, p in (
                    ("Full Ramp 1", results["solvers"]["full"]),
                    ("Reduced short deck", results["solvers"]["reduced"]),
                )
            ]
            + [["Online RGB", stream["settings"], stream["timer"], stream["feedback"]]],
        }


def preload_data(films, folder=None):
    from zipfile import ZipFile

    from checks.motion.preload_films import FILMS
    from forge.repair import preload_pack

    for name, r in read(FILMS).items():
        p = HERE / (name + "-SIM.mp4")
        require(sha(p) == r["sha256"], "changed preloaded film")
        films[name] = {
            "settings": {"a": r["a"], "b": r["b"], "go_frame": 0, "error_px": 2},
            "video": encoded(p.read_bytes()),
        }
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        for frame in ("P88", "P96"):
            path = (folder or Path(tmp)) / (frame + ".zip")
            if folder is None:
                preload_pack.build(Path(tmp) / frame, frame, archive=path)
            with ZipFile(path) as z:
                m = json.loads(z.read("manifest.json"))
            require(m["frame"] == frame and m["dry_only"] and not m["physical_pass"], "wrong optical kit")
            result[frame] = {
                "sha256": m["design_sha256"],
                "times": m["eligible_ms"],
                "zip": encoded(path.read_bytes()),
                "example": {
                    "ms": read(FILMS)[frame.lower() + "-guard"]["ms"],
                    "first": read(FILMS)[frame.lower() + "-start"]["ms"],
                },
            }
    return result


def wheel_data(books=None, folder=None):
    from forge.repair import passage_pack as pp

    if books is None:
        with tempfile.TemporaryDirectory() as tmp:
            books = {k: pp.bank(Path(tmp) / k, k) for k in pp.SPAN}
    films = {}
    for name in ("launch", "watch", "stale", "miss"):
        path, camera = pp.demo_inputs(name)
        films[name] = {"video": encoded(path.read_bytes()), "settings": camera}
    return {
        "films": films,
        "books": books,
        "preloaded": preload_data(films, folder),
        "reasons": pp.REASONS,
        "times": {"large": list(pp.TIMES), "small": list(pp.SMALL)},
    }


def extras(retry_zip):
    """Bundle examples, aggregate comparisons and drawing screens. Keep the test ledgers out."""
    from forge.repair import restart, ruler
    from forge.repair.commission_web import choose_data

    film = read(HERE / "hub-sim.json")
    reference = film["cases"][film["clip"]]
    path = HERE / "unmarked-SIM.mp4"
    require(sha(path) == film["clip_sha256"], "wrong replay")
    with ZipFile(retry_zip) as z:
        designs = {k: z.read(f"frames/{k}/3050/design.json").decode() for k in restart.profiles()}
        branches = {
            k: z.read(k).decode()
            for k in z.namelist()
            if k.startswith("frames/") or k in (*NOTICE, "TEST.md")
        }
    drift = "32/06/G104"
    first = read(HERE / "window-first.json")["runs"][drift]
    second = read(HERE / "window-retry.json")["runs"][drift]["live"]
    from checks.motion.window_test import plan

    pace = {"x": first["x"], "retry": second["x"], "frame": "G104", "crest_mm": plan()[drift]["crest_mm"]}
    samples = restart.samples()
    samples["drift"] = pace
    samples["early"]["retry"] = read(HERE / "window-retry.json")["runs"][restart.FIXTURES["early"]]["live"][
        "x"
    ]
    counts = read(HERE / "window.json")["all"]
    films = {}
    for key, row in read(HERE / "optical-films.json").items():
        clip = HERE / (key + "-SIM.mp4")
        require(sha(clip) == row["sha256"], "changed demonstration")
        films[key] = {"video": encoded(clip.read_bytes()), "camera": row["camera"]}
    return {
        "commission": choose_data(
            retry_zip.parent / "P88Fixed.zip" if (retry_zip.parent / "P88Fixed.zip").is_file() else None
        ),
        "passage": wheel_data(
            folder=retry_zip.parent
            if all((retry_zip.parent / (k + ".zip")).exists() for k in ("P88", "P96"))
            else None
        ),
        "ruler": ruler.catalogue(packets=("G104", "J96")),
        "unmarked": {
            "anchors": reference["initial_only"],
            "video": encoded(path.read_bytes()),
            # Two explicit demonstration clicks on the level section, independent of the forward path.
            "review_anchor": {"frame": 34, "points": [[352, 112], [386, 112]]},
        },
        "timing": {
            "films": films,
            "profiles": restart.profiles(),
            "samples": samples,
            "branches": branches,
            "designs": designs,
            "scores": {
                arm: {k: r[k] for k in ("rescues", "observed_retries", "cost", "held")}
                for arm, r in counts.items()
            },
            "zip": encoded(retry_zip.read_bytes()),
        },
    }


def html_file(data, *, lab=None, more=None):
    if more is None:
        from forge.repair import restart

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Restart.zip"
            restart.build(Path(tmp) / "Restart", path)
            more = extras(path)
    additional = json.dumps(more, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    js = json.dumps(data, allow_nan=False, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    content = (ART / "desk.html").read_text()
    for k, file in [("SANS", "PlexSans.ttf"), ("MONO", "PlexMono.ttf")]:
        content = content.replace("@" + k + "@", encoded((VIEWER / "fonts" / file).read_bytes()))
    content = content.replace("@OFL@", html.escape((VIEWER / "fonts/OFL.txt").read_text()))
    for key in (
        "desk.css",
        "tools.html",
        "tools.css",
        "commission.html",
        "commission.css",
        "commission.js",
        "passage.html",
        "passage.css",
        "passage-reader.js",
        "preload-reader.js",
        "passage.js",
        "ruler.html",
        "ruler.css",
        "ruler.js",
        "hubs.js",
        "locate.js",
        "trace-review.js",
        "retry.js",
        "observe.js",
        "timing.js",
        "policy.js",
        "section.js",
        "desk.js",
        "export.js",
        "render.js",
        "latch.js",
        "brake.js",
    ):
        file = (VIEWER if key == "render.js" else ART) / key
        content = content.replace("@" + key + "@", file.read_text())
    secondary = json.dumps(lab or brake_data(), allow_nan=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    return content.replace("@MORE@", additional).replace("@BRAKE@", secondary).replace("@DATA@", js)


def publish(data, output, archive=None, *, more=None):
    require(not output.exists(), "choose a fresh HTML path")
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text(html_file(data, more=more))
    print("OFFLINE", output, len(data["programs"]), len(data["frames"]), sha(output))
    if archive:
        require(not archive.exists(), "choose a fresh archive")
        archive.parent.mkdir(exist_ok=True, parents=True)
        files = {
            "index.html": output.read_bytes(),
            "OFL.txt": (VIEWER / "fonts/OFL.txt").read_bytes(),
            **{k: (ROOT / k).read_bytes() for k in NOTICE},
        }
        with ZipFile(archive, "x", compression=ZIP_DEFLATED) as z:
            for name, raw in sorted(files.items()):
                t = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                t.external_attr = 0o100644 << 16
                z.writestr(t, raw, compress_type=ZIP_DEFLATED, compresslevel=9)
        with ZipFile(archive) as z:
            require(z.testzip() is None and set(z.namelist()) == files.keys(), "unexpected archive member")
        print("ARCHIVE", archive, sha(archive))


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--out", type=Path, default=ROOT / "out/Repair/index.html")
    cmd.add_argument("--zip", type=Path)
    cmd.add_argument("--cases", nargs="+")
    cmd.add_argument("--data-only", action="store_true")
    o = cmd.parse_args()
    cases = o.cases or read(HERE / "desk.json")
    d = payload(cases)
    if o.data_only:
        require(not o.out.exists(), "use a new output")
        save(o.out, d)
    else:
        publish(d, o.out, o.zip)
