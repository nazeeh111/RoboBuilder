"""Check downloads with Python's independent ZIP reader and exact original Ramp 1 evidence."""

from __future__ import annotations

import argparse
import csv
import json
import tempfile
from pathlib import Path
from zipfile import ZipFile

from forge.io import read, require
from forge.repair.kit import construct, lookup
from robobuilder.real import schedule


def check(folder):
    for case, token in [
        ("rails", "pair-112-8x24-d3"),
        ("brake", "pair-96-8x24-d2@3850"),
        ("wheels", "L80-large-4"),
        ("stop", None),
    ]:
        with ZipFile(folder / (case + ".zip")) as z:
            require(z.testzip() is None and len(set(z.namelist())) == len(z.namelist()), "broken ZIP")
            require(all(Path(k).name == k and not k.startswith(".") for k in z.namelist()), "unsafe name")
            require(
                {
                    "CHANGE.md",
                    "setup.json",
                    "stock.json",
                    "track.json",
                    "NOTICE.md",
                    "LICENSE",
                    "LICENSE-BSD",
                    "LICENSE-DATA",
                }
                <= set(z.namelist()),
                "missing context or notices",
            )
            audit = json.loads(z.read("diagnostics.json"))
            require(audit["hardware_enabled"] is False, "live action")
            if case == "brake":
                require(
                    audit["reference"]["held"] == 0
                    and "0/5 held" in z.read("CHANGE.md").decode()
                    and z.read("CHANGE.md").startswith(b"# Stop"),
                    "missing stop warning",
                )
            if token is None:
                require(
                    not any(k in z.namelist() for k in ("design.json", "program.json", "assembly.json")),
                    "stop contains commands",
                )
                continue
            with tempfile.TemporaryDirectory() as tmp:
                _, path = construct(token, Path(tmp))
                require(
                    path.read_bytes() == z.read("design.json") and lookup(token, path)["passed"],
                    "incorrect design",
                )
                require(
                    json.loads(z.read("program.json")) == schedule(str(path), "ramp", 1), "incorrect timeline"
                )
                parts = [n for step in json.loads(z.read("assembly.json")) for n in step["parts"]]
                require(sorted(parts) == sorted(p["name"] for p in read(path)["parts"]), "unplaced parts")
                rows = list(csv.DictReader(z.read("inventory.csv").decode().splitlines()))
                require(
                    sum(int(r["used"]) for r in rows) == len(parts)
                    and all(int(r["stock"]) - int(r["used"]) == int(r["left"]) >= 0 for r in rows),
                    "inventory mismatch",
                )
        print("Verified", case, token)

    from checks.motion.window_gate import TABLE, draft
    from forge.repair.event import check_proof
    from forge.repair.restart import profiles
    from forge.repair.retry_player import decide

    for k, ms in (("waiting", None), ("trigger", 3500), ("timing", 2750)):
        with ZipFile(folder / (k + ".zip")) as z:
            require(z.testzip() is None and len(set(z.namelist())) == len(z.namelist()), "bad dry packet")
            d = json.loads(z.read("decision.json"))
            require(d["frame"] == "G104" and d["dry_only"] and d["physical_pass"] is None, "unknown decision")
            profile = profiles()["G104"]
            if d["policy"] == "watch":
                profile["cutoff"] = 0

            def values(file, archive=z):
                series = [json.loads(t) for t in archive.read(file + ".jsonl").splitlines()]
                require(all(r["frame"] == i for i, r in enumerate(series)), "gap")
                return [r["x_5mm"] for r in series]

            expected = decide(
                profile, d["crest_mm"], values("first"), values("retry") if d["retry"] else None
            )
            require(
                d["action"] == expected["action"] and d["brake_ms"] == expected["brake_ms"] == ms,
                "different trigger",
            )
            if ms is None:
                require(
                    not set(z.namelist()).intersection({"design.json", "program.json", "reference.json"}),
                    "premature action",
                )
                continue
            with tempfile.TemporaryDirectory() as tmp:
                _, path = draft("G104", ms, Path(tmp))
                proof = json.loads(z.read("reference.json"))
                require(
                    path.read_bytes() == z.read("design.json") and proof == read(TABLE)["G104"][str(ms)],
                    "different program",
                )
                check_proof(str(ms), path, proof)
                require(
                    json.loads(z.read("program.json")) == schedule(str(path), "ramp", 1), "different IR clock"
                )
                require(b"X = -4 and Z = 31.32" in z.read("ASSEMBLY.md"), "wrong G104 ruler")
                require(len(json.loads(z.read("paths.json"))["placements"]) == 31, "missing parts")
                print("Verified G104 timing", ms)

    from forge.repair import passage_pack

    for name, action in (("landing", "patch"), ("recheck", "remeasure"), ("missed", "wheel")):
        with ZipFile(folder / (name + ".zip")) as z, tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            require(z.testzip() is None and len(z.namelist()) == len(set(z.namelist())), "bad camera packet")
            for file in z.namelist():
                dest = (base / file).resolve()
                require(dest.is_relative_to(base.resolve()), "unexpected member")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(z.read(file))
            d = passage_pack.audit(base)
            require(d["action"] == action and d["physical_pass"] is None, "different browser decision")
            if action == "patch":
                require(d["ms"] == 2750 and d["stock_holds"] == 3, "wrong clock")
            else:
                require(not (base / "program.json").exists(), "premature program")
            print("Replayed wheel decision", name, action)
    import subprocess
    import sys

    from checks.motion.distribution import DEFAULT, unpack

    for frame, ms in (("P88", 2750), ("P96", 3050)):
        with ZipFile(folder / (frame + ".zip")) as z, tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            require(z.namelist() == ["reading.json"] and z.testzip() is None, "different browser record")
            for key, raw in unpack(DEFAULT / (frame + ".zip")).items():
                path = base / key
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            (base / "reading.json").write_bytes(z.read("reading.json"))
            cmd = [sys.executable, "-B", "control.py", "--dry-run", "--record", "reading.json", "--json"]
            saved = json.loads(subprocess.check_output(cmd, cwd=base))
            require(saved["program_ms"] == ms and saved["physical_pass"] is None, "different browser program")
            from forge.repair.chassis import HERE

            for flag, tag in [("--verify-first", "start"), ("--verify-retry", "guard")]:
                cmd.extend([flag, str(HERE / (frame.lower() + "-" + tag + "-SIM.mp4"))])
            decoded = json.loads(subprocess.check_output(cmd, cwd=base))
            require(saved == decoded, "different decisions on original video")
            print("Replayed browser and FFmpeg", frame, decoded["observation"]["windows"], ms)

    from checks.motion.commission_screen import replay
    from forge.repair.commission import decide, task_plan

    panel = replay()
    for case, want in (("choose", "P88/early"), ("installed", "P96/camera"), ("measure", None)):
        with ZipFile(folder / (case + ".zip")) as z:
            names = {"task.json", "selection.json", "DECISION.md", "inventory.csv"}
            if want:
                names.add("kit.zip")
                key = "P88Fixed.zip" if want == "P88/early" else "P96.zip"
                require(z.read("kit.zip") == (DEFAULT / key).read_bytes(), "different kit in browser ZIP")
            require(
                z.testzip() is None and set(z.namelist()) == names and len(z.namelist()) == len(names),
                "unexpected parts packet",
            )
            req = json.loads(z.read("task.json"))
            state = json.loads(z.read("selection.json"))
            plan = decide(req, task_plan(req, state["source_sha256"]), panel)
            require(
                plan["action"] == state["action"]
                and plan["selected"] == state["selected"] == want
                and state["dry_only"]
                and state["physical_pass"] is None
                and list(plan["matches"]) == state["fit"],
                "browser and commission disagree",
            )
            stock = list(csv.DictReader(z.read("inventory.csv").decode().splitlines()))
            require(
                sum(int(v["used"]) for v in stock) == 31
                and all(
                    int(v["available"]) == req["inventory"][v["id"]]
                    and int(v["left"]) == int(v["available"]) - int(v["used"])
                    for v in stock
                ),
                "wrong stock",
            )
            print("Matched parts and drawing", case, plan["action"], want)

    from forge.repair import ruler

    for sample, status in (("ambiguous", "ambiguous"), ("drawing", "compare")):
        with ZipFile(folder / (sample + ".zip")) as z, tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            require(len(z.namelist()) == len(set(z.namelist())), "duplicate drawing member")
            for file in z.namelist():
                dest = (base / file).resolve()
                require(dest.is_relative_to(base.resolve()), "unexpected file path")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(z.read(file))
            result = ruler.audit(base)
            require(result["status"] == status and result["physical_success"] is None, "wrong drawing status")
            if status == "compare":
                require(result["time_ms"] == 2250 and not result["stock_crossed"], "wrong reference")
            print("Verified drawing", status, result["time_ms"])


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("folder", type=Path)
    check(cmd.parse_args().folder)
