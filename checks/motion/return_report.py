"""Count missing and wrong point pairs alongside any successful recoveries."""

from __future__ import annotations

import argparse
import csv
import math
import tempfile
from pathlib import Path
from random import Random

from checks.motion.hub_test import error, metrics
from checks.motion.return_test import (
    CLIPS,
    FRAMES,
    INITIAL,
    LEDGER,
    READINGS,
    SLOPES,
    SOURCE,
    draft,
    indices,
    lock,
    plan,
)
from forge.io import ROOT, digest, encode, read, require, save, sha

METHODS = {
    "forward": ("original", "forward"),
    "review": ("review", "forward"),
    "two_anchors": ("original", "both"),
    "review_two": ("review", "both"),
}


def distance(a, b):
    return max(math.dist(p, q) for p, q in zip(a, b, strict=True))


def check(data, physical):
    require(data["lock"] == lock(), "changed reader or evaluation")
    if physical:
        entry = read(SOURCE)
        require(
            sha(SOURCE) == data["annotation"] and set(data["cases"]) == set(CLIPS),
            "wrong physical reservations",
        )
    else:
        items = plan()
        require(
            data["settings"] == digest(items) and data["cases"].keys() == items.keys(), "wrong simulations"
        )
        with tempfile.TemporaryDirectory() as tmp:
            machines = {k: sha(draft(k, INITIAL, Path(tmp) / k)[1]) for k in FRAMES}
    for k, c in data["cases"].items():
        if physical:
            n = c["length"]
            reference = entry["views"][k]
            require(reference["sha256"] == c["sha256"] and indices(n) == reference["indices"], "wrong clip")
            points = reference["pairs"]
        else:
            points = c["points"]
            n = len(points)
            require(
                (n == 49 or c["border"] or c["diverged"])
                and c["design"] == machines[items[k]["frame"]]
                and c["mirror"] == items[k]["mirror"],
                "wrong layout or premature cutoff",
            )
        require(c["anchors"] == {"first": points[0], "end": points[-1]} and n > 2, "wrong manual inputs")
        require(set(c["records"]) == {"original", "review"}, "reader missing")
        for r in c["records"].values():
            require(
                set(r) == {"forward", "backward", "both"} and all(len(v) == n for v in r.values()),
                "missing positions",
            )
            for label, seed in [("forward", points[0]), ("backward", points[-1])]:
                seq = r[label] if label == "forward" else r[label][::-1]
                seen = bool(seed and points[0])
                for i, v in enumerate(seq):
                    if not v or not v["points"]:
                        seen = False
                        continue
                    require(seen and (i > 0 or distance(seed, v["points"]) < 0.01), "gap implicitly filled")
            for i, (a, b, row) in enumerate(zip(r["forward"], r["backward"], r["both"], strict=True)):
                x = (a or {}).get("points")
                y = (b or {}).get("points")
                if x and y:
                    expected = x if 2 * i <= n - 1 else y
                    if distance(x, y) > 4:
                        expected = None
                else:
                    expected = x or y
                require(row["points"] == expected, "invalid two-way registration")


def deposit(dest, obj):
    require(not dest.exists() or read(dest) == obj, "changed deposit")
    if not dest.exists():
        with dest.open("xb") as f:
            f.write(encode(obj) + b"\n")
    print("VERIFIED", dest, sha(dest))


def merge(folder):
    result = {"lock": lock(), "settings": digest(plan()), "cases": {}}
    for s in SLOPES:
        batch = read(folder / f"return-views-{s}.json")
        subset = batch.pop("cases")
        require(
            batch == {k: v for k, v in result.items() if k != "cases"}
            and all(k.startswith(str(s) + "/") for k in subset),
            "wrong shard",
        )
        result["cases"].update(subset)
    check(result, False)
    real = read(folder / "return-gallery.json")
    check(real, True)
    deposit(LEDGER, result)
    deposit(READINGS, real)


def compare(cases, physical, a, b):
    groups = (
        [[[CLIPS[i], CLIPS[i + 1]] for i in range(0, len(CLIPS), 2)]]
        if physical
        else [[[f"{s}/{i}/{frame}" for frame in FRAMES] for i in range(3)] for s in SLOPES]
    )
    rng = Random("return-v1/paired")

    def counts(group):
        return (
            sum(cases[k][a]["correct"] - cases[k][b]["correct"] for k in group),
            sum(cases[k][a]["visible"] for k in group),
        )

    blocks = [[counts(g) for g in angle] for angle in groups]

    def pct(values):
        n, d = map(sum, zip(*values, strict=True))
        return round(100 * n / d, 3) if d else None

    samples = [pct([rng.choice(group) for group in blocks for _ in group]) for _ in range(4096)]
    vals = sorted(v for v in samples if v is not None)
    return {
        "a": a,
        "b": b,
        "change_pp": pct([counts(cases)]),
        "resamples": len(vals),
        "interval_pp": [vals[int(q * len(vals))] for q in (0.025, 0.975)] if vals else None,
    }


def summarize(seq):
    good = [row["error"] for row in seq if row["error"] is not None]
    visible = sum(row["visible"] for row in seq)
    return {
        "checkpoints": len(seq),
        "visible": visible,
        "missing": visible - len(good),
        "unscored_responses": sum(not r["visible"] and r["answered"] for r in seq),
        "correct": sum(r["correct"] for r in seq),
        "disagreements": sum(r["conflict"] for r in seq),
        **metrics(good),
    }


def report(out, physical):
    dataset = "gallery" if physical else "sim"
    source = READINGS if physical else LEDGER
    data = read(source)
    check(data, physical)
    refs = read(SOURCE)["views"] if physical else {}
    cases = {}
    groups = {k: [] for k in METHODS}
    out.mkdir(exist_ok=True, parents=True)
    with (out / f"return-{dataset}.csv").open("w", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(
            [
                "case",
                "method",
                "frame",
                "visible",
                "answered",
                "within_5px",
                "error_a_px",
                "error_b_px",
                "angle_error_deg",
                "direction",
                "conflict",
                "method_recovery",
            ]
        )
        for k, r in data["cases"].items():
            if physical:
                sample = dict(zip(refs[k]["indices"], refs[k]["pairs"], strict=True))
            else:
                sample = dict(enumerate(r["points"]))
            cases[k] = {}
            for key, (method, direction) in METHODS.items():
                seq = []
                for i in sorted(sample)[1:-1]:
                    truth = sample[i]
                    m = r["records"][method][direction][i] or {}
                    pts = m.get("points")
                    err = error(pts, truth) if pts and truth else None
                    correct = err is not None and distance(pts, truth) <= 5
                    row = {
                        "error": err,
                        "correct": correct,
                        "visible": bool(truth),
                        "answered": bool(pts),
                        "conflict": not pts and "difference" in m,
                    }
                    seq.append(row)
                    w.writerow(
                        [
                            k,
                            key,
                            i,
                            int(bool(truth)),
                            int(bool(pts)),
                            int(correct) if truth else "",
                            *(err["pixels"] if err else ("", "")),
                            err["degrees"] if err else "",
                            m.get("direction", "forward" if pts else ""),
                            int(row["conflict"]),
                            int(m.get("recovered", False)),
                        ]
                    )
                cases[k][key] = summarize(seq)
                groups[key].extend(seq)
    totals = {
        a: {
            **summarize(v),
            "all_visible_correct": sum(0 < one[a]["visible"] == one[a]["correct"] for one in cases.values()),
            "full_clips": sum(one[a]["checkpoints"] == one[a]["correct"] for one in cases.values()),
        }
        for a, v in groups.items()
    }
    comparisons = [
        compare(cases, physical, a, b)
        for a, b in (
            ("review", "forward"),
            ("two_anchors", "forward"),
            ("review_two", "review"),
            ("review_two", "two_anchors"),
        )
    ]
    report = {
        "dataset": dataset,
        "reader": data["lock"],
        "source": sha(source),
        "cases": cases,
        "totals": totals,
        "comparisons": comparisons,
        "physical_trials": 0,
        "initial_pairs": sum(bool(c["anchors"]["first"]) for c in data["cases"].values()),
        "additional_pairs": sum(bool(c["anchors"]["end"]) for c in data["cases"].values()),
        "divergences": None if physical else sum(c["diverged"] for c in data["cases"].values()),
        "border_exits": None if physical else sum(c["border"] for c in data["cases"].values()),
    }
    save(out / f"return-{dataset}-results.json", report)
    print(dataset, digest(report))
    for a, v in totals.items():
        print(
            a,
            *[v[k] for k in ("visible", "correct", "missing", "pairs_over_5px", "full_clips", "endpoint_px")],
        )
    print(comparisons)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/return-report")
    a = p.parse_args()
    if a.merge:
        merge(a.merge)
    for physical in (False, True):
        report(a.out, physical)
