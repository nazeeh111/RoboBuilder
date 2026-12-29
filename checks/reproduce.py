"""One offline acceptance run. Optionally re-decode a supplied source gallery.

Each step runs as a separate interpreter in the checkout. No device, downloaded
agent, renderer or network connection is needed for the default recorded replay.
"""

from __future__ import annotations

import argparse
import platform
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.release import json_round
from forge.io import ROOT, STUDY, digest, read, require, save, sha


def run(folder, gallery=None):
    require(not folder.exists(), "select a new output directory")
    if gallery:
        require(gallery.is_dir(), "supply an existing checkout of the source gallery")
    folder = folder.resolve()
    folder.mkdir(parents=True)
    sources = ["--gallery", gallery.resolve()] if gallery else []
    completed = []
    evidence = {}

    def step(label, *args):
        print("Checking", label, flush=True)
        where = folder / (label + ".log")
        with where.open("x") as log:
            command = [sys.executable, *map(str, args)]
            result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=False)
        require(result.returncode == 0, f"{label} failed. See {where}")
        completed.append(label)

    def compare(local, reference):
        actual = read(folder / local)
        expected = read(STUDY / reference)
        require(json_round(actual) == json_round(expected), f"result drift in {reference}")
        evidence[reference] = digest(expected)

    step("source", "checks/pin.py")
    step("kits", "checks/distribute.py", "--check")
    step("firmware", "checks/bridge.py")
    step("package", "-m", "forge", "build", "--out", folder / "Ridge96", "--zip", folder / "Ridge96.zip")
    step("dry", "-m", "forge", "verify", folder / "Ridge96")
    with ZipFile(ROOT / "builds/Ridge96.zip") as z:
        for k in ("design.json", "program.json", "inventory.csv", "assembly.json"):
            require(z.read(k) == (folder / "Ridge96" / k).read_bytes(), f"changed kit file {k}")
    step("inventory", "-m", "forge", "design", "examples/limited.json", "--out", folder / "limited")
    require(
        read(folder / "limited/manifest.json")["variant"].startswith("pair-112-"), "limited stock ignored"
    )
    step("rope", "-m", "forge", "replay", *sources, "--out", folder / "rope.json")
    rope = read(folder / "rope.json")
    require(rope["historical_simulation"]["passed"] and not rope["physical"]["crossed"], "discrepancy lost")
    step("gallery", "-m", "forge", "compare", "--out", folder / "gallery.json")
    compare("gallery.json", "comparison.json")
    step("takes", "-m", "forge", "attempts", "--out", folder / "takes.json")
    compare("takes.json", "trials/report.json")
    for label, file, ref in (
        ("audit", "audit", "audit.json"),
        ("common-start", "matched", "trials/matched.json"),
        ("cross-build", "crossbuild", "trials/crossbuild.json"),
        ("replacement", "redesign", "redesign/report.json"),
        ("reference", "reference_audit", "reference/paired.json"),
        ("fit", "learn_agreement", "agreement/fit.json"),
        ("bound", "opportunity", "agreement/opportunity.json"),
        ("independent", "ledger", "independent.json"),
        ("recount", "results", "recount.json"),
        ("decisions", "diagnosis", "rescue/diagnosis.json"),
    ):
        step(label, f"checks/{file}.py", "--out", folder / (label + ".json"))
        compare(label + ".json", ref)
    for label, file, extra in (
        ("model", "coder_replay", []),
        ("retrieval", "archive_coder", []),
        ("cpu", "portability", []),
        ("disputed", "unstable", []),
        ("spatial", "spatial_replay", []),
        ("half", "spatial_replay", ["--refined"]),
        ("landing", "agreement_eval", []),
        ("fine", "step_sensitivity", []),
    ):
        step(label, f"checks/{file}.py", *extra, "--out", folder / label)
    step("conditional", "checks/rescue.py", "--out", folder / "conditional")
    compare("conditional/report.json", "rescue/report.json")
    compare("cpu/comparison.json", "linux/comparison.json")
    step("broker", "checks/broker_replay.py", "--out", folder / "broker")
    compare("broker/report.json", "coder/broker-replay.json")
    step("camera-hashes", "checks/camera_bundle.py")
    step("camera-decode", "checks/cameras.py")
    step("wheel-support", "checks/containment.py")
    step("preflight", "checks/preflight.py", "--out", folder / "preflight")
    compare("preflight/report.json", "harness/value.json")
    step("report", "-m", "forge", "report", *sources, "--out", folder / "evidence.html")
    summary = {
        "completed": completed,
        "package_design": sha(folder / "Ridge96/design.json"),
        "zip_matches_release": sha(folder / "Ridge96.zip") == sha(ROOT / "builds/Ridge96.zip"),
        "python": platform.python_version(),
        "media": rope["media"],
        "physical_trials_run": 0,
        "recorded_comparisons": evidence,
        "reference_matches": sum(r["reproduced"] for r in read(STUDY / "reference/quick.json")["verdicts"]),
        "scope": "Offline policy replays and native stress checks. Historical official approvals are read from records.",
    }
    save(folder / "verified.json", summary)
    print(f"{len(completed)} steps passed. {rope['media']}. New physical trials 0.")
    print("Historical self-test matches", summary["reference_matches"], "of 10.")
    print("Whole archive byte match", summary["zip_matches_release"])
    print(folder / "verified.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--gallery", type=Path)
    opt = parser.parse_args()
    run(opt.out, opt.gallery)
