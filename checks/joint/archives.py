"""Read only raw BAM acquisitions. Keep response channels out of the acquisition inventory."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

import numpy as np

from forge.io import ROOT, read, require, save

# No calibration files or processed duplicates are used to construct the inputs.
RELEASES = {
    "waveshare_st3025_raw.zip": (
        "i1Cps/duck_mini_pro_headless",
        "st3025-bam-data-v1",
        3979761,
        "ae103fe4f05d825005944a860c5de0a0505cd629698b3b54f1f8ff0404120017",
    ),
    "md300_logs.zip": (
        "mangdangroboticsclub/bam",
        "md300-data-v1",
        58305041,
        "d0ad06eb792c02e94801a91a8fd85c342af4a6f2f82b99c413e2f5c1ebbdf1f6",
    ),
    "unitree_j288_raw.zip": (
        "lachlanhurst/bam",
        "unitree-j288-v1.0.0",
        39766819,
        "4e617b21c61f2f7667e574dc09555164734333c5b8d98089d17eb9bd7cc007d3",
    ),
}
PROFILES = ("sin_sin", "up_and_down", "sin_time_square")
ROOT_DATA = ROOT / "out/bam"
RATE = 100
SECONDS = 6
TIME = np.arange(1 + RATE * SECONDS) / RATE


def secure(p, download):
    owner, tag, n, signature = RELEASES[p.name]
    require(not p.is_symlink(), "expected a regular archive")
    if download and not p.exists():
        url = f"https://github.com/{owner}/releases/download/{tag}/{p.name}"
        with urlopen(url, timeout=120) as r:
            data = r.read(n + 1)
        require(len(data) == n and hashlib.sha256(data).hexdigest() == signature, "unexpected download")
        p.parent.mkdir(exist_ok=True, parents=True)
        with p.open("xb") as f:
            f.write(data)
    require(
        p.is_file() and p.stat().st_size == n and hashlib.sha256(p.read_bytes()).hexdigest() == signature,
        "missing or changed " + p.name,
    )


def split(path):
    if "waveshare" in path or "id_1/" in path or "/l75_m70/" in path:
        return "dev"
    if "id_3/" in path or "/validation/" in path:
        return "last"
    return "transfer"


def describe(name, doc):
    if doc["motor"] == "md300":
        key = "MD" + name.split("/")[1][-1]
        bar = doc["geometry_arm_length"]
        length = bar + doc["geometry_payload_offset"]
        m, a, j = (doc["geometry_" + k] for k in ("payload_mass", "arm_mass", "payload_inertia"))
    else:
        key = "J288" if doc["motor"] == "j288" else "ST3025"
        length = bar = doc["length"]
        m, a, j = doc["mass"], doc["arm_mass"], doc.get("mass_inertia", 0.0)
    setup = f"{key}-{round(bar * 1000):03d}-{round(1000 * m):04d}"
    return {
        "device": key,
        "setup": setup,
        "rig": [bar, a, length, m, j],
        "input": [doc["kp"], doc.get("kd", 0.0)],
        "profile": doc["trajectory"],
        "split": split(name),
    }


def normalized(doc):
    t, q, u, on = np.array(
        [[e["timestamp"], e["position"], e["goal_position"], e["torque_enable"]] for e in doc["entries"]],
        float,
    ).T
    require(np.isfinite([t, q, u, on]).all() and np.all(np.diff(t) > 0), "invalid sampling")
    status = "complete"
    if doc.get("aborted") or t[0] > 0.05 or t[-1] < 5.95 or np.max(np.diff(t)) > 0.1:
        status = "incomplete"
    if not np.all(on == 1):
        status = "power interrupted"
    return status, np.stack([np.interp(TIME, t, k) for k in (u, q)])


def prepare(folder, stage, download=False):
    dest = folder / stage
    require(not dest.is_symlink(), "unexpected cache location")
    dest.mkdir(exist_ok=True, parents=True)
    meta = {}
    count = Counter()
    for filename in RELEASES:
        p = folder / filename
        secure(p, download)
        with zipfile.ZipFile(p) as z:
            for entry in sorted(z.namelist()):
                if not entry.endswith(".json"):
                    continue
                if "/processed/" in entry:
                    count["processed_copy"] += 1
                    continue
                count["raw_" + split(entry)] += 1
                if split(entry) != stage:
                    continue
                body = z.read(entry)
                d = json.loads(body)
                k = hashlib.sha256(body).hexdigest()
                row = describe(entry, d)
                if k in meta:
                    count["duplicate"] += 1
                    continue
                if row["profile"] in PROFILES:
                    reason, v = normalized(d)
                    row["status"] = reason
                    row["trace_sha"] = hashlib.sha256(v.astype("<f8").tobytes()).hexdigest()
                    local = dest / (k + ".npy")
                    if local.exists():
                        require(np.array_equal(np.load(local, allow_pickle=False), v), "cache drift")
                    else:
                        with local.open("xb") as f:
                            np.save(f, v, allow_pickle=False)
                else:
                    row["status"] = "different command"
                count[row["status"]] += 1
                meta[k] = row
        print(filename, count, flush=True)
    info = {"archives": dict(count), "rows": meta}
    target = dest / "manifest.json"
    if target.exists():
        require(read(target) == info, "different inventory")
    else:
        save(target, info)
    return info


def load(folder, stage):
    meta = read(folder / stage / "manifest.json")["rows"]
    tracks = {}
    for k, v in meta.items():
        if "trace_sha" not in v:
            continue
        require(len(k) == 64 and all(c in "0123456789abcdef" for c in k), "bad identity")
        track = np.load(folder / stage / (k + ".npy"), allow_pickle=False)
        require(
            track.shape == (2, len(TIME))
            and hashlib.sha256(track.astype("<f8").tobytes()).hexdigest() == v["trace_sha"],
            "altered trace",
        )
        tracks[k] = track
    return meta, tracks


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("dev", "transfer", "last"))
    p.add_argument("--folder", default=ROOT_DATA, type=Path)
    p.add_argument("--download", action="store_true")
    args = p.parse_args()
    info = prepare(args.folder, args.stage, args.download)
    print(len(info["rows"]), "raw logs indexed")
