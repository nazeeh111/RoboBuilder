"""Recover hash-checked original takes, without reusing gallery crops or publishing media."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.trial_index import HOST, NAME, PIN, get
from forge.evidence import SPLIT, records
from forge.io import STUDY, digest, read, require, save, sha
from forge.vision import frames, signals
from forge.videos import ROPE

STAGE = STUDY / "trials"
REDESIGN = "loop/sonnet-5.5/rope_L1/redesign_design.json"
BASE = f"{HOST}/datasets/{NAME}/resolve/{PIN['revision']}"
MAX_CLIP = 128 * 1024 * 1024


def pull(root, item, expected, cap):
    require(re.fullmatch(r"(?:real|loop)/[A-Za-z0-9._/-]+\.(?:mp4|json)", item) and
            ".." not in Path(item).parts, "unexpected public data path")
    path = root / item
    if not path.exists():
        time.sleep(.35)
        data = get(BASE + "/" + item, cap)
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as f:
            f.write(data)
    require(sha(path) == expected, "different design or trial")
    return path


def sample(root, index):
    anchor = records()[ROPE]["design_sha256"]
    chosen = {p for p, d in index["designs"].items() if d["design_sha256"] == anchor}
    require(len(chosen) == 1, "ambiguous rope original")
    chosen.add(REDESIGN)
    rows = {}
    for r in index["trials"]:
        path = r.get("path")
        if not path:
            continue
        design = index["designs"][path]
        if path not in chosen and not (
            design["obstacle"] in SPLIT["reserved"] and r["use"] == "benchmark"
            and r["recorded_try"] == 0 and design["task"] in ("Cross", "Cross+Print")
        ):
            continue
        require(r["identity"] and r["clip"] and r["sim"] == design["sim_id"] and r["sim"]
                and r["id"] not in rows, "ambiguous trial")
        try:
            raw = pull(root, r["video"], r["clip"], MAX_CLIP)
            motion = signals(frames(raw))
            del motion["motion_curve"]
            item = {"real": motion, "size": raw.stat().st_size}
        except (RuntimeError, ValueError) as err:
            item = {"unavailable": str(err)[:96]}
        rows[r["id"]] = {"clip": r["clip"], "build": design["design_sha256"], **item}
        print("TAKE", json.dumps([r["id"], rows[r["id"]]], separators=(",", ":")), flush=True)
    print("TAKE_INDEX", digest(rows), len(rows), sum("real" in r for r in rows.values()), flush=True)
    save(root / "takes.json", rows)
    return rows


def rejudge(root, index):
    from forge.judge import official

    expected = index["designs"][REDESIGN]
    original = records()[ROPE]
    anchor = [v for v in index["designs"].values() if v["design_sha256"] == original["design_sha256"]]
    require(len(anchor) == 1 and expected["original_sim_id"] == anchor[0]["sim_id"], "wrong ancestor")
    path = pull(root, REDESIGN, expected["design_sha256"], 2 * 1024 * 1024)
    judge = official(path, "rope", 1)
    save(root / "redesign.json", judge)
    print("RB_REPORT " + json.dumps({"id": "retake", **judge}, separators=(",", ":")), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("out/attempts"))
    parser.add_argument("--rerun", action="store_true", help="also check the released redesign in MuJoCo")
    args = parser.parse_args()
    index = read(STAGE / "index.json")
    require(index["source"] == digest(PIN), "incorrect table source")
    actual = sample(args.out, index)
    if args.rerun:
        rejudge(args.out, index)
    require(all("real" in row for row in actual.values()), "incomplete original videos")


if __name__ == "__main__":
    main()
