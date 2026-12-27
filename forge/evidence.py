"""Join the authors' gallery observations to pinned, accepted builds without label leakage."""
from __future__ import annotations

import json
import subprocess
from collections import Counter
from pathlib import Path

from .io import ROOT, STUDY, digest, read, require, sha

SPLIT = read(STUDY / "split.json")
SITE = "ce606cd11281edab7dc90966fa21b02cc3a639a4"
GALLERY = "https://github.com/ghadinehme/robobuilder.github.io"
REF = ROOT / "reference_results"
AGENT = {"opus-5.5": "opus", "sonnet-5.5": "sonnet", "gpt-6-astra": "astra", "gpt-6.1-sol": "sol"}


def split(bench):
    subsets = [group for group in ("development", "reserved") if bench in SPLIT[group]]
    require(len(subsets) == 1, f"unknown, mixed or duplicate split for {bench}")
    return subsets[0]


def key(bench, level, agent):
    return f"{bench.replace('_', '')}-l{level}-{AGENT[agent]}"


def gallery(directory):
    """Fetch only when explicitly requested. Never push or execute page scripts."""
    directory = Path(directory).resolve()
    if not directory.exists():
        directory.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--no-checkout", "--origin", "source",
                        GALLERY + ".git", str(directory)], check=True)
        subprocess.run(["git", "-C", str(directory), "remote", "set-url", "--push", "source",
                        "DISABLED"], check=True)
        subprocess.run(["git", "-C", str(directory), "checkout", "--detach", SITE], check=True)

    def git(*args):
        return subprocess.check_output(["git", "-C", str(directory), *args], text=True).strip()

    require(git("rev-parse", "HEAD") == SITE, "unexpected gallery version")
    require(not git("status", "--porcelain", "--untracked-files=no", "--", "assets/js/data.js",
                    "assets/vid"), "modified gallery evidence")
    return directory


def morphology(design):
    """Ignore names, translations, part order and motor programs for overlap checks."""
    parts = design["parts"]
    low = [min(p["pos_mm"][i] for p in parts) for i in range(3)]
    placed = sorted((p["part"], [round(x-y, 3) for x, y in zip(p["pos_mm"], low)],
                     round(p.get("yaw_deg", 0) % 360, 3), round(p.get("spin_deg", 0) % 360, 3))
                    for p in parts)
    return digest(placed)


def records():
    """Only pre-video variables from Cross and Cross+Print. Light and Fast are different builds."""
    table = read(REF / "results.json")
    out = {}
    for agent, group in table["agents"].items():
        for task, run in group["tasks"].items():
            bench, lvl = task.rsplit("_L", 1)
            level = int(lvl)
            rec = run.get("cross") or run.get("print")
            if not rec:
                continue
            name = key(bench, level, agent)
            require(name not in out, "non-unique benchmark key")
            path = REF / rec["design"]
            d = read(path)
            ids = Counter(p["part"] for p in d["parts"])
            conns = Counter(c["kind"] for c in d["connections"])
            motors = [p["part"] for p in d["parts"] if p["part"] in
                      {"58120c01", "99499c01", "58121c01", "99498c01"}]
            out[name] = {
                "id": name, "bench": bench, "level": level, "agent": agent, "split": split(bench),
                "path": rec["design"], "design_sha256": sha(path), "morphology": morphology(d),
                "rules": rec.get("rules", {}), "specs": rec["printed_parts"], "pieces": rec["pieces"],
                "mass_g": rec["mass_g"], "sim_s": rec["time_s"], "sim_pass": True,
                "printed": bool(rec["printed_parts"]), "motors": len(motors),
                "interfaces": sum(conns.values()), "pins": conns["pin"], "part_types": len(ids),
                "commands": len(d.get("motor_program") or []), "gears": len(d.get("gear_meshes", [])),
                "chains": len(d.get("chains", [])),
            }
    return out


def pair_index(site, subset):
    """No tuning reads reserved outcomes. Only media hashes are used for duplicate exclusion."""
    require(subset in ("development", "reserved"), "unrecognized split")
    site = gallery(site)
    manifest = site / "assets/js/data.js"
    raw = manifest.read_text().split("=", 1)[1].strip()
    rows = json.JSONDecoder().raw_decode(raw)[0]["designs"]
    labels = {r["id"]: r for r in rows}
    catalog = records()
    require(len(labels) == len(rows) and set(labels) <= set(catalog), "conflicting gallery identifiers")
    holdout = {r["morphology"] for r in catalog.values() if r["split"] == "reserved"}
    seen_video = set()
    pairs = {}
    for name, rec in catalog.items():
        paths = [site / "assets/vid" / media / f"{name}.mp4" for media in ("sim", "real")]
        if name in labels and all(p.is_file() for p in paths):
            pair = tuple(sha(p) for p in paths)
            pairs[name] = pair
            if rec["split"] == "reserved":
                seen_video.update(pair)
    result = []
    for name, rec in sorted(catalog.items()):
        if rec["split"] != subset:
            continue
        reason = None
        row = labels.get(name)
        if row is None:
            reason = "not_in_gallery"
        elif name not in pairs:
            reason = "missing_media"
        elif subset == "development" and (rec["morphology"] in holdout or
                                           set(pairs[name]) & seen_video):
            reason = "reserved_duplicate"
        elif (str(row["bench"]) != rec["bench"].replace("_", "") or row["level"] != rec["level"]
              or row["agent"] != AGENT[rec["agent"]] or row["pieces"] != rec["pieces"]
              or row["printed"] != rec["printed"] or abs(row["mass"]-rec["mass_g"]) > 0.501
              or abs(row["sim_t"]-rec["sim_s"]) > 0.0501):
            reason = "ambiguous_design_join"
        if reason:
            result.append({"id": name, "reason": reason})
            continue
        require(type(row["crosses"]) is bool, "expected an adjudicated gallery outcome")
        # Report categorical facts only. Do not copy gallery prose or footage.
        failure = (row.get("failure") or "").lower()
        mode = ("cross" if row["crosses"] else
                "tip" if "tip" in failure or "flip" in failure else
                "off_path" if any(x in failure for x in ("fall", "fell", "veer", "off the")) else
                "suspended" if "hang" in failure else
                "contact" if "centered" in failure or "edge" in failure else "no_cross")
        result.append({"id": name, "design_sha256": rec["design_sha256"],
                       "sim_sha256": pairs[name][0], "real_sha256": pairs[name][1],
                       "crossed": row["crosses"], "mode": mode})
    return {"source_revision": SITE, "manifest_sha256": sha(manifest),
            "upstream": SPLIT["upstream"], "subset": subset, "cases": result}


def dataset(subset, index=None):
    ix = read(STUDY / f"{subset}.json") if index is None else index
    require(ix["subset"] == subset and ix["source_revision"] == SITE and
            ix["upstream"] == SPLIT["upstream"], "invalid evidence provenance")
    catalog = records()
    remaining = {k for k, v in catalog.items() if v["split"] == subset}
    blocked = {v["morphology"] for v in catalog.values() if v["split"] == "reserved"}
    data, missing, hashes = [], [], set()
    for r in ix["cases"]:
        require(r["id"] in remaining, "wrong split or repeated observation")
        remaining.remove(r["id"])
        rec = catalog[r["id"]]
        if "reason" in r:
            missing.append({**rec, "reason": r["reason"]})
            continue
        require(r["design_sha256"] == rec["design_sha256"], "design drift")
        require(type(r["crossed"]) is bool, "unadjudicated outcome")
        require(subset != "development" or rec["morphology"] not in blocked, "shared hardware")
        pair = (r["real_sha256"], r["sim_sha256"])
        require(pair[0] != pair[1] and not hashes.intersection(pair), "repeated clip")
        hashes.update(pair)
        data.append({**rec, **r})
    require(not remaining, "incomplete audit of submitted designs")
    return data, missing


def audit_split(dev, test):
    for k in ("id", "bench", "design_sha256", "morphology", "sim_sha256", "real_sha256"):
        require(not {r[k] for r in dev}.intersection(r[k] for r in test), f"overlap on {k}")
    clips = lambda rows: {r[k] for r in rows for k in ("sim_sha256", "real_sha256")}
    require(not clips(dev) & clips(test), "cross-camera duplicate")
