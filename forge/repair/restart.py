"""A portable, dry timing decision and strict reproducer for three raised frames."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from checks.motion.window_gate import FRAMES, TABLE, approved, draft
from forge.assembly import sequence
from forge.design import inspect
from forge.insertion import screen
from forge.io import ROOT, digest, read, require, save, sha
from forge.package import inventory, table
from forge.repair import event
from forge.repair.chassis import HERE
from forge.repair.kit import task
from forge.repair.retry_player import decide

LOCAL = Path(__file__).parent
NOTICE = ("LICENSE", "LICENSE-BSD", "LICENSE-DATA", "NOTICE.md")
# The first registered G104 failure in each decision category, sorted by case.
FIXTURES = {"early": "23/00/G104", "measure": "32/05/G104"}


def samples():
    from checks.motion.window_test import plan

    first = read(HERE / "window-first.json")["runs"]
    retries = read(HERE / "window-retry.json")["runs"]
    design = plan()
    result = {}
    for label, name in FIXTURES.items():
        q = first[name]
        selected = q["actions"]["selective"]
        require(
            name
            == min(
                k
                for k, r in first.items()
                if k.endswith("/G104") and not r["held"] and r["actions"]["selective"] == selected
            ),
            "changed example",
        )
        example = {"frame": design[name]["frame"], "crest_mm": design[name]["crest_mm"], "x": q["x"]}
        if selected == "live":
            # Just the prefix at the measurement boundary. No actuator or goal traces.
            example["retry"] = retries[name]["live"]["x"]
        result[label] = example
    s = result["early"]
    result["lost"] = {**s, "x": [*s["x"][:4], None]}
    return result


def profiles():
    records = read(TABLE)
    cutoff = read(HERE / "window-fit.json")["selected"]["cutoff"]
    return {
        key: {"span_mm": span, "cutoff": cutoff, "slots_ms": list(approved(records, key))}
        for key, span in FRAMES.items()
    }


def files(home):
    return {
        p.relative_to(home).as_posix(): sha(p)
        for p in sorted(home.rglob("*"))
        if p.is_file() and p != home / "manifest.json" and "__pycache__" not in p.parts
    }


def generate(home):
    home.mkdir(parents=True)
    data = profiles()
    proofs = read(TABLE)
    stock = task()
    save(home / "profiles.json", data)
    for name, meta in data.items():
        frame = home / "frames" / name
        signature = None
        for t in [3050, *meta["slots_ms"]]:
            folder = frame / str(t)
            b, path = draft(name, t, folder)
            v = proofs[name][str(t)]
            event.check_proof(str(t), path, v)
            design = read(path)
            report = inspect(path, stock)
            require(
                report["ok"] and not report["warnings"] and sum(report["bom"].values()) == 31, "invalid build"
            )
            key = digest(event.hardware(design))
            require(signature in (None, key), "geometry drift")
            signature = key
            save(folder / "program.json", report["schedule"])
            save(folder / "reference.json", v)
            if t == 3050:
                steps = sequence(design, b.family, report)
                access = screen(path, steps)
                require(len(access["placements"]) == 31, "incomplete sequence")
                save(frame / "assembly.json", steps)
                save(frame / "paths.json", {"hardware_sha256": signature, **access})
                table(frame / "inventory.csv", inventory(report, stock))
                hubs = {
                    q["name"]: q["pos_mm"] for q in design["parts"] if q["name"] in ("wheel_fr", "wheel_rr")
                }
                x = sum(p[0] for p in hubs.values()) / 2
                require(
                    hubs["wheel_fr"][0] - hubs["wheel_rr"][0] == meta["span_mm"], "wrong marker reference"
                )
                guide = event.guide(design, steps, access, report["schedule"])
                guide = guide.replace("Ridge 96 · Camera brake", name + " · Camera brake").replace(
                    "X = 0 and Z = 31.32", f"X = {x:g} and Z = 31.32"
                )
                require(name in guide and f"X = {x:g} and Z = 31.32" in guide, "incorrect marker guide")
                (frame / "ASSEMBLY.md").write_text(guide)
    for key, v in samples().items():
        save(home / "examples" / (key + ".json"), v)
    for file in ("landmark.py", "window.py", "retry_player.py"):
        shutil.copyfile(LOCAL / file, home / ("control.py" if file == "retry_player.py" else file))
    for k in NOTICE:
        shutil.copyfile(ROOT / k, home / k)
    shutil.copyfile(LOCAL / "retry.md", home / "README.md")
    (home / "TEST.md").write_text(event.TEST)
    return save(
        home / "manifest.json",
        {
            "format": "robobuilder-retry-1",
            "dry_only": True,
            "physical_pass": None,
            "target_pass": None,
            "files": files(home),
        },
    )


def test(home):
    original = read(home / "manifest.json")
    require(
        original["files"] == files(home) and all(not p.is_symlink() for p in home.rglob("*")),
        "changed download",
    )
    with tempfile.TemporaryDirectory() as temp:
        expected = read(generate(Path(temp) / "copy"))
        require(original == expected, "incorrect kit or inventory")
    models = profiles()
    for k, v in samples().items():
        for show in [False, True] if "retry" in v else [False]:
            action = decide(models[v["frame"]], v["crest_mm"], v["x"], v["retry"] if show else None)
            output = subprocess.check_output(
                [
                    sys.executable,
                    "-B",
                    "-E",
                    str(home / "control.py"),
                    "--example",
                    k,
                    *(["--show-retry"] if show else []),
                ],
                text=True,
                timeout=80,
            )
            require(
                "No device opened" in output and action["action"].upper() + " " + v["frame"] in output,
                "wrong decision",
            )
            ms = action["brake_ms"]
            if ms:
                require(f"{ms / 1000:.2f} s   channel 1   A brake" in output, "wrong clock")
            else:
                require(" A brake" not in output, "command before measurement")
    return original


def build(home, archive=None):
    require(not home.is_symlink() and not home.exists(), "choose a new retry kit destination")
    if archive:
        require(
            not archive.exists() and not archive.resolve().is_relative_to(home.resolve()),
            "use a fresh ZIP outside the kit",
        )
    with tempfile.TemporaryDirectory() as temp:
        src = Path(temp) / "new"
        generate(src)
        m = test(src)
        shutil.copytree(src, home)
        require(read(home / "manifest.json") == m and files(home) == m["files"], "damaged output")
    if archive:
        from checks.motion.distribution import archive as pack

        archive.parent.mkdir(parents=True, exist_ok=True)
        pack(archive, {k: (home / k).read_bytes() for k in [*m["files"], "manifest.json"]})
    return m


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "out/Restart")
    p.add_argument("--zip", type=Path)
    p.add_argument("--check", type=Path)
    opt = p.parse_args()
    meta = test(opt.check) if opt.check else build(opt.out, opt.zip)
    print("Dry timing kit ·", len(meta["files"]), "verified files. No physical result.")
