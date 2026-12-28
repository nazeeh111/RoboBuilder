"""Exercise the complete local decision loop on real package data and virtual camera frames."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.forecast import score
from forge.io import ROOT, read, require, sha
from forge.lab import run
from forge.loop import trial_contract
from forge.package import verify
from forge.tracker import red_track


def check(folder):
    record = read(folder / "lab.json")
    require(record["physical_pass"] is None and record["physical_trials"] == 0, "synthetic evidence leaked")
    require(record["proxy_cost"] <= 2.30 and len(record["stages"]) <= 2, "demonstration budget exceeded")
    for stage in record["stages"]:
        clip = folder / stage["video"]
        package = folder / stage["folder"]
        manifest = verify(package)
        require(manifest["physical_pass"] is None and stage["physical_pass"] is None, "real outcome inferred")
        require(
            manifest["design_sha256"] == stage["design_sha256"] and stage["clip_sha256"] == sha(clip),
            "wrong clip or design",
        )
        require(red_track(clip) == stage["path"], "marker track drift")
        try:
            trial_contract(package, clip)
        except ValueError as e:
            require("synthetic lab" in str(e), "expected origin check")
        else:
            raise ValueError("generated fixture accepted by field importer")
    if len(record["stages"]) == 2:
        proposal = read(folder / "proposal.json")
        require(
            proposal["source_clip"] == record["stages"][0]["clip_sha256"]
            and proposal["next"] == record["stages"][1]["variant"],
            "changed proposed program",
        )
    if record["forecast_fingerprint"]:
        forecast = read(folder / "forecast.json")
        try:
            score(forecast, record["forecast_fingerprint"], {}, "untested")
        except ValueError as e:
            require("synthetic lab" in str(e), "expected synthetic evidence gate")
        else:
            raise ValueError("synthetic prediction reached field scoring")
    return record


def main():
    folder = Path("out/release")
    for scene, actions, chassis in (
        ("overrun", ["correct_and_reprogram"], 1),
        ("slip", ["measure", "stop"], 1),
        ("load", ["measure", "revise"], 2),
        ("nominal", ["retain"], 1),
    ):
        dest = folder / scene
        run(dest, scene)
        record = check(dest)
        actual = [r["action"] for r in record["decisions"]]
        require(actual == actions and record["chassis"] == chassis, f"{scene} drift {actual}")
        if "measure" in actual:
            require(record["reading"]["sensor"] == "grip", "unexpected sensor")
        if scene == "overrun":
            require(
                [r["projection"]["reason"] for r in record["stages"]] == ["overrun", "pass"],
                "missing overrun recovery",
            )
        if scene == "load":
            require(not record["stages"][-1]["projection"]["passed"], "lost unsuccessful revision fixture")
        print("Virtual lab", scene, actual, chassis, record["proxy_cost"], flush=True)
    dest = folder / "agreement"
    run(dest, "load", agreement=True, measure=False)
    report = check(dest)
    require(
        report["reading"] is None and report["by_program"] and len(report["by_program"]) == 11,
        "agreement mode must use both models, no extra reading",
    )
    print("Virtual agreement", report["decisions"][-1]["action"], flush=True)
    dest = folder / "restricted"
    run(dest, "overrun", task_path=ROOT / "examples/limited.json")
    result = check(dest)
    require(all(r["variant"].startswith("pair-112-") for r in result["stages"]), "stock violation")
    print("Virtual lab, restricted parts bin", result["stages"][0]["variant"], flush=True)


if __name__ == "__main__":
    main()
