"""Self-contained results and optional hash-checked local observation browser."""

from __future__ import annotations

import json
import os
from base64 import b64encode
from pathlib import Path
from urllib.parse import quote

from .evidence import SITE, dataset, gallery
from .io import ROOT, STUDY, read, require, sha
from .videos import ROPE, load_signals

STATIC = ROOT / "forge/viewer"


def _comparison(filename, title, note, interval_key="intervals"):
    r = read(STUDY / filename) if isinstance(filename, str) else filename
    if filename == "comparison.json":
        r = r["menu"]
    ids = sorted({(e["bench"], e["level"], e["seed"]) for e in r["episodes"]})
    rows = {}
    for key in ids:
        label = f"{key[0]} · {key[1]} · seed {key[2]}"
        entries = {
            x["arm"]: {f: x[f] for f in ("tries", "success", "requests", "cost", "actions")}
            for x in r["episodes"]
            if (x["bench"], x["level"], x["seed"]) == key
        }
        require(len(entries) == len(r["summary"]), "incomplete comparison")
        rows[label] = entries
    return {
        "title": title,
        "note": note,
        "summary": r["summary"],
        "pairs": rows,
        "intervals": r[interval_key],
    }


def _preflight():
    from .preflight import cleared

    report = read(STUDY / "harness/value.json")
    runs = read(STUDY / "harness/preflight.json")["test_runs"]
    settings = {}
    for row in report["episodes"]:
        policy = row["arm"]
        if policy not in ("fixed", "value"):
            continue
        cell = settings.setdefault(row["cell"], {"fixed": 0, "value": 0, "readings": [], "programs": {}})
        cell[policy] += row["success"]
        if policy == "value":
            key = row["program"]
            cell["programs"][key] = cell["programs"].get(key, 0) + 1
            if row["read_mm"] is not None:
                cell["readings"].append(row["read_mm"])
    for name, cell in settings.items():
        cell["margins"] = {k: cleared(v[name])["margin_mm"] for k, v in runs.items()}
    keys = ("main", "forecast", "by_regime", "noise_mm", "value_minus_other")
    return {**{k: report[k] for k in keys}, "settings": settings}


def payload(out, site):
    local = gallery(site) if site else None
    protected = read(STUDY / "media.json")
    expected = {r["path"]: r["sha256"] for r in protected["media"]}

    def source(name):
        file = f"assets/vid/{name}.mp4"
        require(file in expected, "unregistered video")
        if local:
            path = local / file
            require(sha(path) == expected[file], "video drift")
            return quote(os.path.relpath(path, out.parent))
        return None

    entries = {}
    for subset in ("reserved", "development"):
        rows, _ = dataset(subset)
        audio_free = load_signals(subset, rows)
        for r in rows:
            name = r["id"]
            obs = audio_free[name]
            entries[name] = {
                "bench": r["bench"],
                "agent": r["agent"],
                "level": r["level"],
                "subset": subset,
                "physical": r["crossed"],
                "mode": r["mode"],
                "mass": r["mass_g"],
                "pieces": r["pieces"],
                "sim_s": r["sim_s"],
                "sha": r["design_sha256"],
                "path": r["path"],
                "sim": source("sim/" + name),
                "real": source("real/" + name),
                "camera": {
                    k: {f: obs[k][f] for f in ("frames", "motion_span", "active_fraction", "flags")}
                    for k in ("sim", "real")
                },
            }
    entries[ROPE]["retest"] = source("loop/" + ROPE + "-real")
    from .landing import SCENES
    from .landing import source as landing_source
    from .trials import source as trial_source

    published = trial_source()
    secondary = read(STUDY / "trials/report.json")
    matched = read(STUDY / "trials/matched.json")
    rev = read(STUDY / "trials/source.json")["revision"]
    links = {}
    for event in published["trials"]:
        if event.get("path"):
            links.setdefault(event["path"], []).append(
                {
                    "try": event["recorded_try"],
                    "label": event["label"],
                    "clip": event["clip"],
                    "video": quote(event["video"]),
                    "path": quote(event["path"]),
                }
            )
    for k, row in secondary["initial"].items():
        if k in entries:
            entries[k]["attempts"] = sorted(links[row["path"]], key=lambda t: t["try"])
            entries[k]["early"] = row["early_overlap"]
            entries[k]["attempt_sha"] = published["designs"][row["path"]]["design_sha256"]
            entries[k]["match"] = row["match"]
    for path, row in secondary["redesigns"].items():
        k = row["original"]
        if k in entries:
            entries[k]["followup"] = {
                "sha": published["designs"][path]["design_sha256"],
                "path": quote(path),
                "trials": sorted(links.get(path, []), key=lambda t: t["try"]),
            }
    # The quick sample includes an original that is absent from the gallery.
    # Its trial-zero link comes from the published trial table only.
    references = []
    probes = read(STUDY / "reference/recheck.json")["verdicts"]
    for record in read(STUDY / "reference/quick.json")["verdicts"]:
        entry = secondary["initial"][record["id"]]
        zero = next((t for t in links[entry["path"]] if t["try"] == 0), None)
        references.append(
            {
                **record,
                "recording": zero,
                "probe": probes.get(record["id"], {}).get("probe", "").replace("_", " "),
            }
        )
    prediction = read(STUDY / "comparison.json")["prediction"]
    audit = read(STUDY / "audit.json")
    tests = [
        _comparison(
            "coder/report.json",
            "Qwen3 · 10 configurations",
            "Fifty paired trials per arm. The same local coding model, 16 programs, 12 official passes. "
            "No accepted program succeeded in 35 trials. Every arm solved the other 15. "
            "An experiment costs 0.20, a new chassis 0.80 and a speed reading 0.10.",
        ),
        _comparison(
            "comparison.json",
            "Historical menu",
            "Ten obstacle and level combinations with five common order seeds. Only exact filmed builds are eligible. "
            "The model authors differ across the menu. One test costs 1 plus pieces / 200, with 0.5 for printing. "
            "An unanswered measurement costs 0.20 and uses one of two slots.",
        ),
        _comparison(
            "virtual.json",
            "Six-program screen",
            "Sixty synthetic episodes. 56 had identical outcomes across all six programs. A virtual build costs one "
            "unit, an additional reading 0.20. This first study does not discount reprogramming.",
        ),
        _comparison(
            "active.json",
            "Active controller · 16 cells",
            "Eighty synthetic episodes per arm. The controller compares a revision, reprogramming and an extra reading. "
            "A retry costs 0.20, new hardware adds 0.80 and a speed reading costs 0.10. A stop counts against success.",
            "paired_intervals",
        ),
    ]
    if (STUDY / "rescue/report.json").is_file():
        tests.append(
            _comparison(
                "rescue/report.json",
                "Qwen3 · conditional retry",
                "Twelve fresh simulated cells, each with five seeds. The same code language and prices as the first Qwen3 "
                "study. The guard can condition on the first failure, buy one sensor reading, narrow the grammar or stop.",
                "guard_minus_others",
            )
        )
    coding = read(STUDY / "archive-coder/report.json")
    for k, title in (("all", "Qwen3 · real try 0"), ("strict", "Qwen3 · strict try 0")):
        tests.append(
            _comparison(
                coding[k],
                title,
                "Qwen3 selects a complete filmed program. Every arm starts from the same choice. "
                "The second call can use measured camera motion. A pre-build hint uses the score before "
                "any video update. An unanswered request costs the final slot. "
                + (
                    "Exact files with no early recording overlap."
                    if k == "strict"
                    else "All matched initial recordings."
                ),
            )
        )
    for filename, title, note in (
        (
            "linux/coder.json",
            "Qwen3 · 10 cells · Linux",
            "Second-CPU check of the 50-case experiment. The candidate library, hidden outcomes and coding limits are identical.",
        ),
        (
            "linux/rescue.json",
            "Qwen3 · 12 cells · Linux",
            "Conditional retry on the planar engine. Each row uses the same first program. Recovery may require new beams or just a timing change.",
        ),
        (
            "spatial/report.json",
            "Qwen3 · 3D at 1 ms",
            "Same settings and first choices as the Linux planar experiment, evaluated in three dimensions with a free chassis and lateral offsets.",
        ),
        (
            "spatial/refined/report.json",
            "Qwen3 · 3D at 0.5 ms",
            "The full 720 outcomes repeated at half the step. 14 verdicts changed, including 13 in one operating cell.",
        ),
    ):
        tests.append(
            _comparison(
                filename,
                title,
                note,
                "intervals" if filename == "linux/coder.json" else "guard_minus_others",
            )
        )
    if (STUDY / "agreement/report.json").exists():
        tests.append(
            _comparison(
                "agreement/report.json",
                "Qwen3 · shorter decks",
                "A new test of 12 held-out platform lengths. The agreement policy uses the lower of forecasts from the planar and spatial models. The adjustment must pay for a reading in both.",
                "agreement_minus_others",
            )
        )
    filters = {}
    for k, subset in secondary["reserved"].items():
        filters[k] = {key: subset[key] for key in ("total", "intervals")}
        filters[k]["scores"] = subset["prediction"]["summary"]
    for key, name in (("all", "Original try 0"), ("strict", "Try 0 · strict subset")):
        tests.append(
            _comparison(
                secondary["reserved"][key]["try_zero"],
                name,
                "Eight recorded tasks, each replayed with five order seeds. Camera cues and labels come "
                "from the first individually numbered recording. Historical prices and two slots apply. "
                + (
                    "All 29 matched designs before the common-rule filter."
                    if key == "all"
                    else "Only identical files with no exact recording in the first-build collection."
                ),
            )
        )
    return {
        "spatial": read(STUDY / "spatial/refined/sensitivity.json"),
        "attempts": filters,
        "replacements": read(STUDY / "redesign/report.json"),
        "reference": references,
        "landing": {**landing_source(), "conditions": SCENES},
        "preflight": _preflight(),
        "opportunity": read(STUDY / "agreement/opportunity.json"),
        "matched": matched,
        "hf": rev,
        "gallery": entries,
        "prediction": prediction,
        "experiments": tests,
        "contact": audit["contact"],
        "permutations": audit["order"]["all_order_means"],
        "media": bool(local),
        "edition": SITE,
    }


def create(out, site=None):
    out = Path(out)
    out.parent.mkdir(exist_ok=True, parents=True)
    body = payload(out, site)
    html = (STATIC / "study.html").read_text()
    html = html.replace("@font@", b64encode((STATIC / "fonts/PlexSans.ttf").read_bytes()).decode())
    html = html.replace("@license@", (STATIC / "fonts/OFL.txt").read_text())
    html = html.replace(
        "@data@",
        json.dumps(body, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c"),
    )
    out.write_text(html)
    return out
