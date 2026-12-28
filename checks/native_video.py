"""Recover hash-checked original takes, without reusing gallery crops or publishing media."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.trial_index import HOST, NAME, PIN
from forge.evidence import SPLIT, records
from forge.io import STUDY, digest, read, require, save
from forge.vision import frames, signals
from forge.videos import ROPE

STAGE = STUDY / "trials"
REDESIGN = "loop/sonnet-5.5/rope_L1/redesign_design.json"
BASE = f"{HOST}/datasets/{NAME}/resolve/{PIN['revision']}"
MAX_CLIP = 512 * 1024 * 1024


def pull(root, item, expected, cap):
    require(
        re.fullmatch(r"(?:real|loop)/[A-Za-z0-9._/-]+\.(?:mp4|json)", item) and ".." not in Path(item).parts,
        "unexpected public data path",
    )
    path = root / item
    if not path.exists():
        time.sleep(0.35)
        path.parent.mkdir(exist_ok=True, parents=True)
        request = Request(BASE + "/" + item, headers={"User-Agent": "RoboBuilder-reproduction/1.0"})
        try:
            with urlopen(request, timeout=90) as src, tempfile.TemporaryFile(dir=path.parent) as tmp:
                require(src.status == 200 and src.url.startswith("https://"), "incomplete response")
                h = hashlib.sha256()
                for chunk in iter(lambda: src.read(1024 * 1024), b""):
                    require(tmp.tell() + len(chunk) <= cap, "file exceeds download limit")
                    h.update(chunk)
                    tmp.write(chunk)
                require(h.hexdigest() == expected, "digest mismatch on download")
                tmp.seek(0)
                with path.open("xb") as dest:
                    for chunk in iter(lambda: tmp.read(1024 * 1024), b""):
                        dest.write(chunk)
        except HTTPError as exc:
            raise RuntimeError(f"public recording HTTP {exc.code}") from None
        except URLError as exc:
            raise RuntimeError(f"public recording unavailable ({type(exc.reason).__name__})") from None
    with path.open("rb") as saved:
        require(
            path.stat().st_size <= cap and hashlib.file_digest(saved, "sha256").hexdigest() == expected,
            "different design or trial",
        )
    return path


def sample(root, index, only=""):
    anchor = records()[ROPE]["design_sha256"]
    chosen = {p for p, d in index["designs"].items() if d["design_sha256"] == anchor}
    require(len(chosen) == 1, "ambiguous rope original")
    chosen.add(REDESIGN)
    rows = {}
    for r in index["trials"]:
        path = r.get("path")
        if not path or (only and r["id"] != only):
            continue
        design = index["designs"][path]
        if path not in chosen and not (
            design["obstacle"] in SPLIT["reserved"]
            and r["use"] == "benchmark"
            and r["recorded_try"] == 0
            and design["task"] in ("Cross", "Cross+Print")
        ):
            continue
        require(
            r["identity"] and r["clip"] and r["sim"] == design["sim_id"] and r["sim"] and r["id"] not in rows,
            "ambiguous trial",
        )
        try:
            raw = pull(root, r["video"], r["clip"], MAX_CLIP)
            motion = signals(frames(raw))
            del motion["motion_curve"]
            item = {"real": motion, "size": raw.stat().st_size}
        except (RuntimeError, ValueError) as err:
            item = {"unavailable": str(err)[:96]}
        rows[r["id"]] = {"clip": r["clip"], "build": design["design_sha256"], **item}
        print("TAKE", json.dumps([r["id"], rows[r["id"]]], separators=(",", ":")), flush=True)
    require(rows, "no such eligible trial")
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
    parser.add_argument("--only", default=os.environ.get("RB_TAKE", ""), help="retry one exact trial ID")
    args = parser.parse_args()
    index = read(STAGE / "index.json")
    require(index["source"] == digest(PIN), "incorrect table source")
    actual = sample(args.out, index, args.only)
    if args.rerun:
        rejudge(args.out, index)
    require(all("real" in row for row in actual.values()), "incomplete original videos")
    from forge.trials import observations
    from forge.policy import cue

    stored = observations()
    require(set(actual) == ({args.only} if args.only else set(stored)), "unexpected set of takes")
    for k, v in actual.items():
        a, b = stored[k], v
        for key in ("clip", "build", "size"):
            require(a[key] == b[key], f"drift in {key} on {k}")
        require(cue(a) == cue(b), "changed camera classification")
        # Same decoder tolerances as the gallery's real-camera channel.
        x, y = a["real"], b["real"]
        require(abs(x["frames"] - y["frames"]) <= 1, "changed frame count")
        for f in ("active_fraction", "motion_span"):
            require(
                x[f] == y[f] or (None not in (x[f], y[f]) and abs(x[f] - y[f]) < 0.03),
                "changed video measurements",
            )
    print("Verified recorded clips and decision inputs", len(actual))


if __name__ == "__main__":
    main()
