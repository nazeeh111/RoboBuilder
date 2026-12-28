"""Inspect just the public real-trial and final-design table schemas.

No dataset scripts, Hugging Face account, media, filesystem-wide cache or
trust_remote_code. Only immutable dataset files are read after resolving
the revision. No individual outcome is read by the schema inspection.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.io import STUDY, read, require, save, sha

HOST = "https://huggingface.co"
NAME = "DeCoDELab/RoboBuilder"
API = f"{HOST}/api/datasets/{NAME}"
TABLES = ("real_videos", "final_designs")
CAP = 8 * 1024 * 1024
PIN = read(STUDY / "trials/source.json")


def get(url, limit=CAP):
    request = Request(url, headers={"User-Agent": "RoboBuilder-reproduction/1.0"})
    try:
        with urlopen(request, timeout=60) as r:
            require(r.status == 200 and r.url.startswith("https://"), "incomplete dataset response")
            data = r.read(limit + 1)
    except HTTPError as ex:
        raise RuntimeError(f"public table HTTP {ex.code}") from None
    except URLError as ex:
        raise RuntimeError(f"public table unavailable ({type(ex.reason).__name__})") from None
    require(0 < len(data) <= limit, "unexpected or oversized dataset response")
    return data


def index(revision):
    require(re.fullmatch("[0-9a-f]{40}", revision), "immutable revision required")
    entries = json.loads(get(f"{API}/tree/{revision}/data"))
    tables = {}
    for entry in entries:
        path = entry["path"]
        if not path.endswith(".parquet"):
            continue
        require(re.fullmatch(r"data/[a-zA-Z0-9_-]+\.parquet", path), "unexpected table path")
        for name in TABLES:
            if path.split("/")[1].split(".")[0].split("-")[0] == name:
                require(name not in tables, "expected one file per table")
                require(0 < entry["size"] <= CAP, "table size guard")
                tables[name] = {k: entry[k] for k in ("path", "size", "oid")}
                if entry.get("lfs"):
                    tables[name]["sha256"] = entry["lfs"]["oid"]
    require(set(tables) == set(TABLES), "dataset table layout changed")
    return revision, tables


def open_table(folder, revision, row):
    dest = folder / row["path"]
    raw = (
        dest.read_bytes()
        if dest.exists()
        else get(f"{HOST}/datasets/{NAME}/resolve/{revision}/{row['path']}", row["size"])
    )
    require(len(raw) == row["size"] and raw[:4] == raw[-4:] == b"PAR1", "incomplete parquet table")
    h = hashlib.sha256(raw).hexdigest()
    if row.get("sha256"):
        require(h == row["sha256"], "table content changed")
    else:
        ref = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        require(ref == row["oid"], "git blob drift")
    if not dest.exists():
        dest.parent.mkdir(exist_ok=True, parents=True)
        with dest.open("xb") as f:
            f.write(raw)
    require(sha(dest) == h, "changed local copy")
    import pyarrow.parquet as pq

    table = pq.ParquetFile(io.BytesIO(raw))
    row.update(
        sha256=h, rows=table.metadata.num_rows, columns={f.name: str(f.type) for f in table.schema_arrow}
    )
    return table


def prepare(folder):
    spec = folder / "tables.json"
    previous = read(spec) if spec.exists() else None
    rev, meta = index(PIN["revision"])
    print("Public revision", rev, flush=True)
    tables = {key: open_table(folder, rev, row) for key, row in meta.items()}
    summary = {"source": NAME, "revision": rev, "tables": meta}
    require(summary == PIN, "unexpected trial table content or schema")
    if previous:
        require(summary == previous, "public inputs changed")
    else:
        save(spec, summary)
    print("TABLE_SCHEMA " + json.dumps(summary, sort_keys=True, separators=(",", ":")), flush=True)
    return summary, tables


def describe(tables):
    for name, table in tables.items():
        rows = table.read().to_pylist()
        counts = {
            col: sorted(Counter(str(r[col]) for r in rows).items())
            for col in ("used_in", "task", "agent", "verdict")
            if col in rows[0]
        }
        print("TABLE_COUNTS", name, json.dumps(counts), flush=True)
        for cohort in counts["used_in"]:
            view = [row for row in rows if str(row["used_in"]) == cohort[0]]
            r = next((row for row in view if row["obstacle"] == "rope" and row["level"] == "L1"), view[0])
            example = {k: str(v)[:115] for k, v in r.items() if k not in ("failure", "note", "verdict")}
            print("KEY_EXAMPLE", name, json.dumps(example), flush=True)
            if name == "real_videos":
                print(
                    "COVERAGE",
                    cohort[0],
                    json.dumps(
                        {
                            key: len({r[key] for r in view if r[key]})
                            for key in ("video", "video_id", "design", "paired_sim_id")
                        }
                    ),
                    flush=True,
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("out/public"))
    args = parser.parse_args()
    _, tables = prepare(args.out)
    describe(tables)
