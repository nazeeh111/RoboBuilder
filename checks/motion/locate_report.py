"""Score the one-pair test after recording both traces. Never fill missing measurements."""

from __future__ import annotations

import argparse
import csv
import math
import tempfile
from pathlib import Path
from random import Random
from statistics import median

from checks.motion.locate_test import (
    BASE,
    CLIPS,
    FRAMES,
    LEDGER,
    METHODS,
    SOURCE,
    VIEWS,
    indices,
    lock,
    machine,
    plan,
)
from forge.io import ROOT, digest, read, require, save, sha


def valid(p):
    return (
        type(p) is list
        and len(p) == 2
        and all(
            type(x) is list
            and len(x) == 2
            and all(type(t) in (float, int) and math.isfinite(t) for t in x)
            and 0 <= x[0] < 480
            and 0 <= x[1] < 270
            for x in p
        )
    )


def truth(data, physical):
    require(data["lock"] == lock(), "different readers")
    cases = data["cases"]
    result = {}
    if physical:
        refs = read(SOURCE)
        require(
            data["labels_sha256"] == sha(SOURCE)
            and list(CLIPS) == refs["keys"]
            and refs["views"].keys() == cases.keys() == set(CLIPS),
            "different historical test",
        )
        media = {x["path"]: x["sha256"] for x in read(ROOT / "study/media.json")["media"]}
        for k, c in cases.items():
            v = refs["views"][k]
            require(
                c["sha256"] == v["sha256"] == media[f"assets/vid/real/{k}.mp4"]
                and 1 < c["n"] <= 37
                and indices(c["n"]) == v["indices"],
                "different recording",
            )
            result[k] = dict(zip(v["indices"], v["pairs"], strict=True))
    else:
        schedule = plan()
        require(schedule.keys() == cases.keys() and data["settings"] == digest(schedule), "other settings")
        with tempfile.TemporaryDirectory() as tmp:
            designs = {f: sha(machine(f, BASE, Path(tmp) / f)) for f in FRAMES}
        for k, c in cases.items():
            spec = schedule[k]
            require(
                1 <= c["n"] == len(c["points"]) <= 49
                and c["design"] == designs[spec["frame"]]
                and c["mirror"] == spec["mirror"],
                "different robot or projection",
            )
            result[k] = dict(enumerate(c["points"]))
    for k, c in cases.items():
        ref = result[k]
        require(all(p is None and physical or valid(p) for p in ref.values()), "invalid reference")
        require(c["records"].keys() == set(METHODS), "missing reader")
        for m, seq in c["records"].items():
            require(len(seq) == c["n"], "missing samples")
            missing = 0
            done = not ref[0]
            for i, r in enumerate(seq):
                p = r and r["points"]
                if done:
                    require(r is None, "a stopped reader restarted without a click")
                if not p:
                    missing += 1
                    done = done or not i or m == "original" or missing > 4
                    continue
                require(valid(p), "malformed position")
                if not i:
                    require(max(errors(p, ref[0])) < 0.01, "first marks changed")
                if m == "search":
                    require(r["afterGap"] == missing and missing < 4, "unmarked recovery")
                missing = 0
    return result


def errors(p, r):
    return [math.dist(a, b) for a, b in zip(p, r, strict=True)]


def measures(data, refs):
    for k, c in sorted(data["cases"].items()):
        ref = refs[k]
        for i, goal in ref.items():
            if not i:
                continue
            moved = bool(goal and ref[0] and max(errors(goal, ref[0])) > 5)
            for m in METHODS:
                r = c["records"][m][i]
                got = r and r["points"]
                err = errors(got, goal) if got and goal else []
                yield {
                    "case": k,
                    "frame": i,
                    "method": m,
                    "visible": int(bool(goal)),
                    "moved": int(moved),
                    "answered": int(bool(got)),
                    "after_gap": r.get("afterGap", 0) if got else None,
                    "error_a_px": round(err[0], 5) if err else None,
                    "error_b_px": round(err[1], 5) if err else None,
                    **{f"within_{t}px": int(bool(err) and max(err) <= t) for t in (3, 5, 8)},
                }


def counts(rows):
    visible = [s for s in rows if s["visible"]]
    answered = [s for s in visible if s["answered"]]
    correct = sum(s["within_5px"] for s in answered)
    errors = sorted(s[k] for s in answered for k in ("error_a_px", "error_b_px"))
    names = {s["case"] for s in visible}
    return {
        "visible": len(visible),
        "correct": correct,
        "wrong": len(answered) - correct,
        "missed": len(visible) - len(answered),
        "unreadable": len(rows) - len(visible),
        "answers_on_unreadable": sum(r["answered"] for r in rows if not r["visible"]),
        "median_point_error": round(median(errors), 5) if errors else None,
        "p95_point_error": errors[math.ceil(len(errors) * 0.95) - 1] if errors else None,
        "within_3px": sum(r["within_3px"] for r in answered),
        "within_8px": sum(r["within_8px"] for r in answered),
        "clips_with_visible": len(names),
        "complete_clips": sum(all(s["within_5px"] for s in visible if s["case"] == k) for k in names),
        "correct_after_gap": sum(r["within_5px"] for r in answered if r["after_gap"]),
        "wrong_after_gap": sum(1 - r["within_5px"] for r in answered if r["after_gap"]),
    }


def paired(rows, physical):
    matched = {}
    for row in rows:
        if row["visible"]:
            matched.setdefault((row["case"], row["frame"]), {})[row["method"]] = row["within_5px"]
    groups = {}
    differences = []
    for (k, i), p in matched.items():
        d = p["search"] - p["original"]
        differences.append(d)
        if physical:
            slope, group = "gallery", k.rsplit("-", 1)[0]
        else:
            slope, group, _ = k.split("/")
        pair = groups.setdefault(slope, {}).setdefault(group, [0, 0])
        pair[0] += d
        pair[1] += 1
    strata = [list(g.values()) for _, g in sorted(groups.items())]
    require(
        len(strata) == (1 if physical else 4) and all(len(g) == (6 if physical else 4) for g in strata),
        "incomplete clusters",
    )
    rng = Random("locate-v1/" + ("gallery" if physical else "simulation"))
    draws = []
    for _ in range(4096):
        block = [rng.choice(g) for g in strata for _ in g]
        delta, total = map(sum, zip(*block, strict=True))
        draws.append(100 * delta / total)
    draws.sort()
    return {
        "groups": sum(map(len, strata)),
        "gained": differences.count(1),
        "lost": differences.count(-1),
        "difference_pp": round(100 * sum(differences) / len(differences), 4),
        "interval_pp": [round(draws[int(t * len(draws))], 4) for t in (0.025, 0.975)],
    }


def report(out, physical):
    p = VIEWS if physical else LEDGER
    name = "locate-gallery" if physical else "locate-sim"
    data = read(p)
    refs = truth(data, physical)
    rows = list(measures(data, refs))

    def total(entries):
        return {m: counts([s for s in entries if s["method"] == m]) for m in METHODS}

    result = {
        "source_sha256": sha(p),
        "scope": "Historical images with approximate single-review references."
        if physical
        else "Projected landmarks in unmarked simulation.",
        "new_physical_trials": 0,
        "physical_task_success": None,
        "clips": len(refs),
        "numerical_failures": None if physical else sum(v["diverged"] for v in data["cases"].values()),
        "short_clips": [k for k, v in data["cases"].items() if v["n"] < (37 if physical else 49)],
        "overall": total(rows),
        "paired": paired(rows, physical),
        "by_clip": {k: total([s for s in rows if s["case"] == k]) for k in refs},
        # An additional sensitivity analysis after seeing static frames when placing the manual landmarks.
        "posthoc_more_than_five_pixels_from_start": total([s for s in rows if s["moved"]]),
    }
    save(out / (name + "-results.json"), result)
    with (out / (name + ".csv")).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(name, result["overall"], result["paired"], flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "out/locate-report")
    args = parser.parse_args()
    for real in (False, True):
        report(args.out, real)
