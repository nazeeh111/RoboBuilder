"""Reconstruct only the decision-independent facts in licensed public tables.

Join on the authors' exact design paths. Resolve the full programs and the
content IDs of videos. No trajectory, frame, free-text note or model is used
to decide inclusion. All inferences about outcomes live in forge.trials.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.trial_index import API, HOST, NAME, PIN, get, prepare
from forge.evidence import morphology
from forge.io import STUDY, digest, read, require, save, sha

REV = PIN["revision"]
TRIALS = STUDY / "trials"
COHORTS = ("benchmark", "hardware_loop")


def content_ids(folder, videos):
    """Look up immutable file IDs without downloading any of the video contents."""
    cache = folder / "video-files.json"
    if cache.exists():
        entries = read(cache)
    else:
        entries = json.loads(get(f"{API}/tree/{REV}/real?recursive=true&limit=1000"))
        require(len(entries) < 1000, "incomplete tree, resolve pagination before proceeding")
        save(cache, entries)
    hashes = {}
    for entry in entries:
        name = entry["path"]
        if name not in videos:
            continue
        h = entry.get("lfs", {}).get("oid")
        require(h and re.fullmatch("[a-f0-9]{64}", h), "missing video SHA-256")
        require(name not in hashes, "duplicate video path")
        hashes[name] = h
    require(hashes.keys() == videos, f"video tree missing {len(videos - hashes.keys())} files")
    return hashes


def program(folder, path):
    require(
        re.fullmatch(r"(?:runs|loop)/[a-zA-Z0-9._/-]+\.json", path) and ".." not in Path(path).parts,
        "unexpected design path",
    )
    local = folder / path
    if not local.exists():
        time.sleep(0.3)
        raw = get(f"{HOST}/datasets/{NAME}/resolve/{REV}/{path}", 2 * 1024 * 1024)
        local.parent.mkdir(exist_ok=True, parents=True)
        with local.open("xb") as f:
            f.write(raw)
    design = read(local)
    require(isinstance(design, dict) and "parts" in design and "connections" in design, "design schema")
    return {
        "design_sha256": sha(local),
        "canonical_sha256": digest(design),
        "morphology": morphology(design),
        "commands": digest(design.get("motor_program")),
        "physical": digest({k: v for k, v in design.items() if k not in ("description", "name")}),
        "hardware": digest({k: design.get(k, []) for k in ("parts", "connections", "gear_meshes", "chains")}),
        "loops": len(design.get("chains", [])),
    }


def project(folder):
    meta, tables = prepare(folder)
    videos = tables["real_videos"].read().to_pylist()
    submissions = tables["final_designs"].read().to_pylist()
    unique = {r["video"] for r in videos if r["video"]}
    hashes = content_ids(folder, unique)
    require(len({r["video_id"] for r in videos}) == len(videos), "non-unique video id")
    index = defaultdict(list)
    for r in submissions:
        if r["design"]:
            index[r["design"]].append(r)
    candidates = {r["design"] for r in videos if r["used_in"] in COHORTS and r["design"]}
    candidates.update(r["design"] for r in submissions if r["used_in"] == "hardware_loop" and r["design"])
    valid = {}
    for path in sorted(candidates):
        matches = index[path]
        if len(matches) != 1:
            print("QUARANTINE", path, len(matches), flush=True)
            continue
        row = matches[0]
        detail = {
            k: row[k]
            for k in (
                "used_in",
                "task",
                "agent",
                "level",
                "obstacle",
                "sim_id",
                "original_sim_id",
                "crossed",
                "cross_time_s",
                "n_pieces",
                "mass_g",
                "real_pass",
                "sims_used",
            )
        }
        detail["print_count"] = len(row["printed_parts"] or [])
        detail.update(program(folder, path))
        valid[path] = detail
    trials = []
    for v in videos:
        label = v["verdict"]
        require(label in ("pass", "fail", None), "unrecognized verdict")
        row = {"use": v["used_in"], "clip": hashes.get(v["video"])}
        if v["used_in"] in COHORTS:
            path = v["design"]
            row.update(
                id=v["video_id"],
                recorded_try=v["try"],
                path=path,
                sim=v["paired_sim_id"],
                label=label,
                video=v["video"],
            )
            row["identity"] = bool(
                path in valid
                and all(v[k] == valid[path][k] for k in ("agent", "obstacle", "level", "used_in"))
            )
        trials.append(row)
    result = {"source": digest(meta), "designs": valid, "trials": trials}
    print(
        "COHORTS",
        dict(Counter(r["use"] for r in trials)),
        len(valid),
        "design files",
        len(set(hashes.values())),
        "distinct video files",
        flush=True,
    )
    return result


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=Path("out/public"))
    cli.add_argument("--record", action="store_true", help="export derived facts for independent review")
    args = cli.parse_args()
    projection = project(args.out)
    save(args.out / "index.json", projection)
    print("PUBLIC_PROJECTION", digest(projection), flush=True)
    if args.record:
        # Each line is a typed, publicly redistributable measurement. Never print source files.
        for path, row in projection["designs"].items():
            print("DESIGN_RECORD", json.dumps([path, row], sort_keys=True, separators=(",", ":")))
        for row in projection["trials"]:
            print("TRIAL_RECORD", json.dumps(row, sort_keys=True, separators=(",", ":")))
    else:
        require(projection == read(TRIALS / "index.json"), "trial metadata or design file drift")


if __name__ == "__main__":
    main()
