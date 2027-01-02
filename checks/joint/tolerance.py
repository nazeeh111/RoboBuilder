"""Final release scorecard. Replay the product itself against the filed decision path."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

from checks.joint.judge import HERE
from forge.io import digest, encode, read, require, sha
from forge.joint.design import Program
from forge.joint.package import binary, render
from forge.joint.task import Rig

DIR = HERE / "tolerance"
METHODS = ("original", "nominal", "veto", "atlas")


def report(sources):
    text = [
        "# Release check on unfamiliar joints",
        "",
        "Of 48 simulated failures, the release rescued **24** and wasted **two rebuilds**. Both judges returned the same counts. There are 24 new machine draws with two workpieces each. This is the fourth simulation split. The previous three informed development. The [protocol](TOLERANCE.md), [filed choices](tolerance/Branches.zip), [worlds](tolerance/worlds.json) and [grades](tolerance/Grades.zip) cover all attempts.",
        "",
        "| Engine | Rule | Rescued | Stopped | Wasted / built | Spring limits | Attempts per rescue | Mean cost |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    notes = []
    for token, engine in (("box", "Box2D"), ("mj", "MuJoCo")):
        res = sources[token]
        require(res["engine"] == token and res["programs"] == sha(DIR / "Branches.zip"), "ledger mismatch")
        rows = res["rows"]
        matrix = {}
        with ZipFile(DIR / "Branches.zip") as z:
            require(
                sha(DIR / "worlds.json") == json.loads(z.read("receipt"))["truth"],
                "incorrect judge conditions",
            )
            for method in METHODS:
                outcomes = []
                for k in sorted(read(DIR / "worlds.json")["cases"]):
                    row = json.loads(z.read(k + ".json"))
                    require(digest(row["input"]).startswith(k), "different design")
                    r = Rig.parse(row["input"]["task"])
                    for j, opt in enumerate(row["results"]):
                        v = rows[f"{k}/{j}/{method}"]
                        value = opt["outputs"].get(method)
                        require(
                            not v["baseline"] and v["probe"] == opt["fee"] and bool(value) == v["attempt"],
                            "invalid assignment",
                        )
                        if value:
                            p = Program.restore(value)
                            bill = p.verify(r)
                            require(
                                len(p.eyes) == v["parts"] and r.price(p.eyes) == v["price"],
                                "invalid inventory",
                            )
                            if method in ("atlas", "veto"):
                                for eye in bill:
                                    limit = eye["spring"]["rated"]
                                    require(
                                        (limit - eye["margins"]["force_margin_N"]) * 1.07 <= limit + 1.0e-9,
                                        "insufficient tolerance",
                                    )
                        else:
                            require(not v["passed"] and not v["parts"] and not v["price"], "phantom command")
                        outcomes.append(
                            [
                                v["passed"],
                                v["parts"] > 0 and not v["passed"],
                                v["price"] + v["probe"] + 40 * (not v["passed"]),
                                not v["attempt"],
                                v["parts"] > 0,
                                "spring limit" in v["failures"],
                                v["probe"] > 0,
                                v["prefix_contact"],
                            ]
                        )
                matrix[method] = np.array(outcomes, float)
                wins, waste, cost, stops, builds, limits, reads, touches = matrix[method].sum(0)
                label = {
                    "original": "Initial search",
                    "nominal": "Resynthesis",
                    "veto": "Veto only",
                    "atlas": "Release",
                }[method]
                text.append(
                    f"| {engine} | {label} | {wins:.0f} | {stops:.0f} | {waste:.0f} / {builds:.0f} | {limits:.0f} | {(48 - stops) / wins:.2f} | {cost / 48:.2f} |"
                )
        notes.append(
            f"{engine} · {reads:.0f} paid readings per method. The original arm touched the workpiece in {touches:.0f} of 48 loaded trials. All planners saw the free stroke."
        )
        for m in METHODS[:-1]:
            delta = (matrix["atlas"] - matrix[m])[:, :3].reshape(24, 2, 3).mean(1) * [100, 100, 1]
            sample = np.random.default_rng(397).integers(24, size=(4096, 24))
            lo, hi = np.percentile(delta[sample].mean(axis=1), [2.5, 97.5], axis=0)
            values = ", ".join(
                f"{title} {v:+.1f} [{a:+.1f}, {b:+.1f}]"
                for title, v, a, b in zip(
                    ("rescue", "waste", "cost"), delta.mean(axis=0), lo, hi, strict=True
                )
            )
            notes.append(f"{engine} vs {m} · {values}.")
    text += [
        "",
        "**Original** uses the first search. **Nominal** adds the wider release check and the search for complementary springs after a stop. **Veto** also withholds plans that could exceed spring ratings at 7% extra stiffness. **Release** tries to replace such plans using a lower allowable nominal force. All use the same gauge reading if requested. It is idealized, obtained at a cost on a separate fixture. Attempts count simulated changes and exclude probes. A stop earns no success. A waste is a failed rebuild per assignment. Cost includes parts, probes and 40 task units per miss or stop.",
        "",
        "The methods have different compute allowances. Compared to veto, the release can use another 3,072 model-program runs and up to eight checks across the stress set on each withdrawn plan. Compare the [matched restart](FINAL.md) for a similar search ceiling. A nominal part marked too close to its limit may still have succeeded in a particular draw. The screen sacrifices some successes.",
        "",
        "Differences are release minus each comparator, in percentage points per assignment for rescue and waste and task units for cost. Brackets are 95% paired percentile intervals, 4,096 resamples of the 24 whole machines. Families follow the development generator. These tests give no estimate of hardware reliability.",
        "",
    ]
    text += ["* " + v for v in notes]
    return "\n".join(text) + "\n"


def reproduce(k):
    with ZipFile(DIR / "Branches.zip") as z:
        row = json.loads(z.read(k + ".json"))

    def kit(reply):
        request = {
            "threads": 1,
            "resolution_deg": 0.23,
            "kind": "provided CSV",
            "query": True,
            "gauge": reply,
            "rate_tolerance_pct": 7.0,
        }
        return render(
            {
                "Task.json": binary(row["input"]["task"]),
                "Request.json": binary(request),
                "Observation.csv": row["input"]["trace"].encode(),
            }
        )

    base = kit(None)
    done = {}
    for reply, opt in zip(row["answers"], row["results"], strict=True):
        if reply:
            quote = json.loads(base["Decision.json"])["measurement"]
            require(quote["read_deg"] == reply["angle_deg"], "wrong gauge")
            if reply["Nm"] not in done:
                done[reply["Nm"]] = kit(reply)
            result = done[reply["Nm"]]
        else:
            result = base
        actual = json.loads(result.get("Motor.json", b"null"))
        expected = opt["outputs"].get("atlas")
        require(bool(actual) == bool(expected), f"changed decision {k}")
        if actual:
            require(
                actual["eyes"] == expected["eyes"]
                and all(
                    np.allclose(actual[key], expected[key], rtol=0.0, atol=1.0e-7)
                    for key in actual
                    if key != "eyes"
                ),
                "changed program",
            )
    return k


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--collect", type=Path)
    p.add_argument("--rebuild", action="store_true")
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    grade = DIR / "Grades.zip"
    paper = HERE / "RELEASE.md"
    if a.collect:
        sources = {k: read(a.collect / f"rated-{k}.json") for k in ("box", "mj")}
        text = report(sources)
        with ZipFile(grade, "x") as z:
            for k, v in sources.items():
                z.writestr(ZipInfo(k + ".json"), encode(v), compress_type=ZIP_DEFLATED, compresslevel=9)
        paper.write_text(text)
    with ZipFile(grade) as z:
        require(
            paper.read_text() == report({k: json.loads(z.read(k + ".json")) for k in ("box", "mj")}),
            "different paired report",
        )
    print("Verified final inventory, force margins and both solvers' scores.")
    if a.rebuild:
        keys = sorted(read(DIR / "worlds.json")["cases"])
        with ProcessPoolExecutor(a.workers) as ex:
            for i, key in enumerate(ex.map(reproduce, keys)):
                print("Rebuilt", i + 1, key, flush=True)
