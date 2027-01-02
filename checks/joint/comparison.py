"""Check the final paired scorecard against program records and the per-engine grade ledgers."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

from checks.joint.judge import HERE
from checks.joint.refinement import METHODS
from forge.io import digest, encode, read, require, sha
from forge.joint.design import Program
from forge.joint.task import Rig

DIR = HERE / "refinement"


def report(summary):
    lines = [
        "# After the first design fails",
        "",
        "Simulation only. Two workpieces per machine, 24 new parameter draws. The two judges replay the same choices. See the [protocol](REFINE.md), [filed commands](refinement/Branches.zip) and [all grades](refinement/Grades.zip). Each engine saw the same failures. The 40-unit cost of a miss or stop is added to springs, kits and gauge fees.",
        "",
        "| Engine | Method | Rescued / 48 | Stopped | Wasted / built | Mean cost | Extra search + checks¹ |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    notes = []
    adverse = []
    for key, engine in (("box", "Box2D"), ("mj", "MuJoCo")):
        report = summary[key]
        require(
            report["engine"] == key and sha(DIR / "Branches.zip") == report["programs"],
            "wrong engine or choices",
        )
        rows = report["rows"]
        data = {}
        with ZipFile(DIR / "Branches.zip") as z:
            require(json.loads(z.read("receipt"))["truth"] == sha(DIR / "worlds.json"), "wrong observations")
            for method in METHODS:
                records = []
                for rig in sorted(read(DIR / "worlds.json")["cases"]):
                    row = json.loads(z.read(rig + ".json"))
                    r = Rig.parse(row["input"]["task"])
                    require(digest(row["input"]).startswith(rig), "input ID")
                    for j in range(2):
                        details = row["results"][j]
                        v = rows[f"{rig}/{j}/{method}"]
                        require(
                            not v["baseline"] and v["probe"] == details["fee"], "wrong denominator or fee"
                        )
                        p = details["outputs"][method]
                        require(
                            bool(p) == v["attempt"] and (bool(p) or not v["passed"]), "no credit for stop"
                        )
                        if p:
                            prog = Program.restore(p)
                            prog.verify(r)
                            require(
                                len(prog.eyes) == v["parts"] and r.price(prog.eyes) == v["price"],
                                "different parts",
                            )
                        n, extra, fine = v["extra"]
                        require(
                            extra <= 3072 and v["extra"] == details["effort"].get(method, [0, 0, 0]), "budget"
                        )
                        records.append(
                            [
                                int(v["passed"]),
                                int(bool(v["parts"]) and not v["passed"]),
                                v["price"] + v["probe"] + 40 * (not v["passed"]),
                                int(not p),
                                int(bool(v["parts"])),
                                extra,
                                fine,
                                n,
                                int(v["probe"] > 0),
                                int(v["prefix_contact"]),
                            ]
                        )
                data[method] = np.array(records)
                tally = data[method].sum(0)
                good, waste, cost, stop, built, search, verify, _analytic, probes, touched = tally
                lines.append(
                    f"| {engine} | {method} | {good:.0f} | {stop:.0f} | {waste:.0f} / {built:.0f} | {cost / 48:.2f} | {search / 48:.0f} + {verify / 48:.0f} |"
                )
        notes.append(
            f"{engine} had {probes:.0f} paid readings per method and paddle contact in {touched:.0f} of the opening trials. The planner received the free stroke in every case."
        )
        for method in METHODS[:-1]:
            delta = data["atlas"][:, :3] - data[method][:, :3]
            dif = delta.reshape(24, 2, 3).mean(1)
            samples = np.random.default_rng(885).integers(24, size=(4096, 24))
            low, high = np.percentile(dif[samples].mean(1), [2.5, 97.5], axis=0)
            units = np.array([100.0, 100.0, 1.0])
            diff = ", ".join(
                f"{name} {m:+.1f} [{l:+.1f}, {h:+.1f}]"
                for name, m, l, h in zip(
                    ("rescue", "waste", "cost"), dif.mean(0) * units, low * units, high * units, strict=True
                )
            )
            notes.append(f"{engine} vs {method} · {diff}.")
        adverse.append(
            [k for k, v in rows.items() if k.endswith("/atlas") and v["attempt"] and not v["passed"]]
        )
    lines.extend(
        [
            "",
            "¹ Extra model trajectories per assignment, beyond the shared first search and the release checks. Both further searches cap new trajectories at 3,072 plus a separate verification of at most eight finalists. The new geometry search spends more analytical work. The ceiling does not equalize wall time.",
            "",
            "**Original** prices a gauge from a coarse ensemble. **Review** tries to disprove that choice with all retained free-stroke fits and the gauge boundaries. **Repeat** responds to a stop by restarting the original search using those remaining loads. **Atlas** instead pairs complementary spring torque curves, then optimizes control. All four have the same measurement. The last two only search again if the review stops with viable models.",
            "",
            "Change from each comparator to atlas. Rescues and waste in percentage points per assignment, costs in task units. Brackets show 95% paired intervals from 4,096 resamples of whole machines. The suite deliberately stresses near-ambiguous contacts. No independent robot, hardware trial or new task family is included.",
            "",
        ]
    )
    lines.extend("* " + s for s in notes)
    lines.append("")
    common = sorted(set(adverse[0]) & set(adverse[1]))
    lines.append(
        f"Both judges rejected {len(common)} of the same attempted atlas repairs. A design may still fail in hardware even if both independent numerical checks agree."
    )
    if common:
        k = common[0]
        lines.append("")
        lines.append(
            f"For example, §{k}§ failed with {', '.join(summary['box']['rows'][k]['failures'])} in Box2D and {', '.join(summary['mj']['rows'][k]['failures'])} in MuJoCo. The file before the first slash identifies the case in the archive.".replace(
                "§", chr(96)
            )
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--collect", type=Path)
    p = a.parse_args()
    ledger = DIR / "Grades.zip"
    summary = HERE / "FINAL.md"
    if p.collect:
        data = {k: read(p.collect / f"final-{k}.json") for k in ("box", "mj")}
        text = report(data)
        with ZipFile(ledger, "x") as z:
            for k, value in data.items():
                z.writestr(ZipInfo(k + ".json"), encode(value), compress_type=ZIP_DEFLATED, compresslevel=9)
        summary.write_text(text)
    with ZipFile(ledger) as z:
        require(
            summary.read_text() == report({k: json.loads(z.read(k + ".json")) for k in ("box", "mj")}),
            "different paired summary",
        )
    print("Verified choices, costs and uncertainty, 24 paired machines per engine.")
