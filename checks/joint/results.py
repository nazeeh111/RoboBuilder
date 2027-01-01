"""Regenerate both comparative reports from raw simulator grades, without the solvers."""

from __future__ import annotations

import argparse
import functools
import json
import operator
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

from checks.joint.judge import HERE, expand
from checks.joint.statistics import markdown, summarize
from forge.io import encode, read, require, sha

FILES = [f"{engine}{step}" for engine in ("box", "mj") for step in (10, 20)] + ["review-box", "review-mj"]


def measured(first, second):
    detail = [
        "## Paired loads after review",
        "",
        "These are 24 fresh parameter draws in four familiar families, each with an early and a late contact. Both workpieces give the same reading at the midpoint. In the choice condition a different measurement can distinguish them. The planner chose the same gauge before and after review. The fixed condition forces the midpoint. See [the registration](REVIEW.md).",
        "",
        "| Judge | Gauge | Release check | Rescues / 48 | Wasted / built | Stops | Mean cost | Extra simulations |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    notes = []
    for e, res in (("Box2D", first), ("MuJoCo", second)):
        require(res["programs"] == sha(HERE / "Branches.zip"), "changed plans")
        rows = res["rows"]
        for mode in ("choice", "fixed"):
            comparisons = []
            for version in ("original", "review"):
                block = {
                    k[0:16] + k[16:18]: v
                    for k, v in sorted(rows.items())
                    if k.endswith("/" + mode + "/" + version)
                }
                require(
                    len(block) == 48 and not any(v["baseline"] for v in block.values()), "wrong denominator"
                )
                out = list(block.values())
                comparisons.append(
                    np.array(
                        [
                            [
                                v["passed"],
                                v["parts"] > 0 and not v["passed"],
                                v["price"] + v["probe"] + 40 * (not v["passed"]),
                            ]
                            for v in out
                        ],
                        float,
                    )
                )
                n = sum(bool(v["parts"]) for v in out)
                stops = sum(not v["attempt"] for v in out)
                good, waste, total = comparisons[-1].sum(0)
                extra = sum(v["checks"] for v in out) / 48 if version == "review" else 0.0
                detail.append(
                    f"| {e} | {mode} | {version} | {good:.0f} | {waste:.0f} / {n} | {stops} | {total / 48:.2f} | {extra:.1f} |"
                )
            delta = comparisons[1] - comparisons[0]
            # Two matched loads per machine.
            vals = delta.reshape(24, 2, 3).mean(axis=1)
            ids = np.random.default_rng(717).integers(24, size=(4096, 24))
            draws = vals[ids].mean(axis=1)
            lo, hi = np.percentile(draws, [2.5, 97.5], axis=0)
            text = [
                f"{label} {m * f:+.1f} [{a * f:+.1f}, {b * f:+.1f}]"
                for m, a, b, label, f in zip(
                    vals.mean(axis=0), lo, hi, ["rescue", "waste", "cost"], [100, 100, 1], strict=True
                )
            ]
            notes.append(f"* {e} {mode} · " + ", ".join(text) + ".")
        any_motion = sum(v["delta_rad"] > 1e-5 for k, v in rows.items() if k.endswith("/choice/review"))
        touches = sum(v["touched"] for k, v in rows.items() if k.endswith("/choice/review"))
        notes.append(
            f"* {e} · {any_motion} late opening traces differed from their early partner by more than 0.00001 rad. {touches} of the 48 opening motions touched the paddle."
        )
    return "\n".join(
        detail
        + [
            "",
            "Extra simulations are the mean additional stress rollouts per decision including stops. Search and gauges are fixed. Differences are revised minus original. Rescue and waste are percentage points per assignment. Cost is in task units. Intervals are 95% paired percentiles from 4,096 resamples of whole machines.",
            "",
            *notes,
        ]
    )


def reports(data):
    primary = functools.reduce(operator.iadd, (expand(HERE, data[k + "10"]) for k in ("box", "mj")), [])
    fine = functools.reduce(operator.iadd, (expand(HERE, data[k + "20"]) for k in ("box", "mj")), [])
    summary = summarize(primary)
    text = markdown(summary)
    checks = []
    for engine in ("box", "mj"):
        coarse = [v for v in primary if v["engine"] == engine]
        drift = {k["case"] for k in coarse if k["prefix_delta"] > 1e-5}
        flips = [
            i
            for i, j in zip(primary, fine, strict=True)
            if i["engine"] == engine and i["passed"] != j["passed"]
        ]
        checks.append(
            f"* {engine} · {len(drift)} of 24 workpiece rigs had an opening angle difference above 0.00001 rad between any load and the unloaded repeat. Halving the step to 0.5 ms changed {len(flips)} method outcomes, including {sum(v['method'] == 'adaptive' for v in flips)} adaptive outcomes."
        )
    text += "\n\n## Sensitivity and work\n\n" + "\n".join(checks)
    work = list(read(HERE / "work.json").values())
    text += "\n\nMean prior-fit and search plus verification trajectories per rig follow. These are simulator counts, not equal time. The four gauge policies reuse candidates. Search allows 1,536 trajectories plus audit checks on each possible response. The elapsed-time fields in the raw receipt include shared fitting only for gauge policies, so are unsuitable for timing comparisons.\n\n"
    for label in sorted(work[0]):
        f, w = np.mean([[x[label][0], x[label][2]] for x in work], axis=0)
        text += f"* {label} · {f:.1f} + {w:.1f}\n"
    text += "\n" + measured(data["review-box"], data["review-mj"]) + "\n"
    return text, summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--collect", type=Path)
    a = p.parse_args()
    path = HERE / "Executions.zip"
    if a.collect:
        data = {k: read(a.collect / (k + ".json")) for k in FILES}
        text, summary = reports(data)
        with ZipFile(path, "x") as z:
            for k, v in {**data, "summary": summary}.items():
                z.writestr(ZipInfo(k + ".json"), encode(v), compress_type=ZIP_DEFLATED, compresslevel=9)
        (HERE / "RESULTS.md").write_text(text)
    with ZipFile(path) as z:
        text, summary = reports({k: json.loads(z.read(k + ".json")) for k in FILES})
        require(
            encode(summary) == z.read("summary.json") and text == (HERE / "RESULTS.md").read_text(),
            "summary mismatch",
        )
    print("Verified assigned runs, time step comparisons and paired results.")
