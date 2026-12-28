"""Measure only the held-out hardware loop and its exact try-one controls.

Download public material by a pinned digest. Preserve no frames, executable
files, text annotations or memory of other takes in the measurements.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.native_video import MAX_CLIP, pull
from forge.evidence import SPLIT, morphology
from forge.io import ROOT, STUDY, digest, read, require, save
from forge.trials import source
from forge.vision import frames, signals

HOME = STUDY / "redesign"


def scope(index):
    designs = index["designs"]
    pairs = {}
    wanted = {}
    for path, row in designs.items():
        if (
            row["used_in"] != "hardware_loop"
            or row["obstacle"] not in SPLIT["reserved"]
        ):
            continue
        candidates = [
            earlier
            for earlier, r in designs.items()
            if r["used_in"] == "benchmark" and r["sim_id"] == row["original_sim_id"]
        ]
        require(
            len(candidates) == 1 and row["original_sim_id"],
            "missing or ambiguous parent",
        )
        previous = candidates[0]
        parent = designs[previous]
        require(
            all(row[f] == parent[f] for f in ("level", "obstacle", "agent"))
            and all(
                row[f] != parent[f]
                for f in ("hardware", "morphology", "commands", "physical")
            )
            and row["crossed"]
            and parent["crossed"],
            "out of scope or same design",
        )
        require(previous not in pairs.values(), "repeated ancestor")
        pairs[path] = previous
        for item in index["trials"]:
            src = item.get("path")
            if src != path and not (src == previous and item["recorded_try"] == 1):
                continue
            name = item["id"]
            require(
                item["identity"]
                and item["clip"]
                and item["use"] == designs[src]["used_in"]
                and item["sim"] == designs[src]["sim_id"]
                and name not in wanted,
                "ambiguous follow-up",
            )
            wanted[name] = {k: item[k] for k in ("clip", "path", "video")}
    require(len(pairs) == 9 and len(wanted) == 33, "cohort changed")
    require(len({v["clip"] for v in wanted.values()}) == len(wanted), "reused take")
    return pairs, wanted


def geometry(path, record):
    obj = read(path)
    require(
        digest(obj) == record["canonical_sha256"]
        and morphology(obj) == record["morphology"]
        and digest(obj.get("motor_program")) == record["commands"],
        "incorrect replacement",
    )
    # Same whitelisted definitions as forge.evidence.records. Total stock
    # also counts loose links, so n_pieces need not equal len(parts).
    return {
        "build": record["design_sha256"],
        "motors": sum(
            p["part"] in {"58120c01", "99499c01", "58121c01", "99498c01"}
            for p in obj["parts"]
        ),
        "pins": sum(c["kind"] == "pin" for c in obj["connections"]),
        "commands": len(obj.get("motor_program") or []),
        "gears": len(obj.get("gear_meshes", [])),
        "chains": len(obj.get("chains", [])),
    }


def retrieve(root, name, expected, cap):
    for attempt in range(3):
        try:
            return pull(root, name, expected, cap)
        except (RuntimeError, TimeoutError, URLError, ConnectionError):
            if attempt == 2:
                raise RuntimeError(f"unavailable pinned input {name}") from None
            time.sleep(2**attempt)


def measure(root):
    index = source()
    pairs, videos = scope(index)
    output = {"designs": {}, "takes": {}}
    for path in sorted(pairs):
        row = index["designs"][path]
        local = retrieve(root, path, row["design_sha256"], 2 * 1024 * 1024)
        output["designs"][path] = geometry(local, row)
        print("REDESIGN_SHAPE", json.dumps([path, output["designs"][path]]), flush=True)
    for tid, item in sorted(videos.items()):
        clip = retrieve(root, item["video"], item["clip"], MAX_CLIP)
        signal = signals(frames(clip))
        del signal["motion_curve"]
        result = {
            "clip": item["clip"],
            "build": index["designs"][item["path"]]["design_sha256"],
            "real": signal,
            "size": clip.stat().st_size,
        }
        output["takes"][tid] = result
        print(
            "REDESIGN_TAKE",
            json.dumps([tid, result], separators=(",", ":")),
            flush=True,
        )
    print("REDESIGN_MEDIA", digest(output), flush=True)
    save(root / "measurements.json", output)
    return output


def verify(data, reference):
    require(data["designs"] == reference["designs"], "replacement features differ")
    require(data["takes"].keys() == reference["takes"].keys(), "different controls")
    for name, row in data["takes"].items():
        expected = reference["takes"][name]
        require(
            all(row[k] == expected[k] for k in ("clip", "size", "build")),
            "take mismatch",
        )
        a, b = row["real"], expected["real"]
        require(abs(a["frames"] - b["frames"]) <= 1, "frame count changed")
        for f in ("active_fraction", "motion_span"):
            require(
                a[f] == b[f] or (None not in (a[f], b[f]) and abs(a[f] - b[f]) < 0.03),
                "changed camera measurement",
            )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=ROOT / "out/redesign-media")
    measured = measure(cli.parse_args().out)
    if (HOME / "measurements.json").exists():
        verify(measured, read(HOME / "measurements.json"))
