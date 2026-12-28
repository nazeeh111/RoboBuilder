"""Linux checkout acceptance. No live port, API key, simulator patch or private dataset."""

from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.io import STUDY, read, require
from forge.report import create
from forge.loop import replay
from forge.package import named, archive, verify, motor_test
from forge.evaluate import evaluate
from forge.trials import assess, source, observations
from checks.matched import run as matched
from checks.crossbuild import run as crossbuild


def json_round(x):
    """Allow last-bit arithmetic differences in probability and interval calculations."""
    if isinstance(x, dict):
        return {str(k): json_round(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [json_round(v) for v in x]
    return round(x, 10) if isinstance(x, float) else x


def main():
    base = Path("out/release")
    kit = base / "Ridge96"
    named("ridge96", kit, base / "inputs", rerun=True)
    print(motor_test(kit))
    verify(kit)
    judge = read(kit / "checks.json")["judge"]
    print("RB_REPORT " + json.dumps({"id": "release", **judge}, separators=(",", ":")), flush=True)
    archive(kit, base / "Ridge96.zip")
    res = replay(base / "gallery")
    pair = res["published_trials"]
    require(
        [sum(t["crossed"] for t in pair[k]["trials"]) for k in ("original", "redesign")] == [0, 3],
        "physical retest lineage drift",
    )
    print(res["case"], res["media"], res["diagnosis"]["action"], flush=True)
    actual = evaluate()
    expected = read(STUDY / "comparison.json")
    require(actual["menu"]["summary"] == expected["menu"]["summary"], "comparison drift")
    attempt_report = assess(source(), observations())
    require(
        json_round(attempt_report) == json_round(read(STUDY / "trials/report.json")),
        "try-zero analysis drift",
    )
    require(
        json_round(matched()) == json_round(read(STUDY / "trials/matched.json")),
        "matched first proposal drift",
    )
    require(
        json_round(crossbuild()) == json_round(read(STUDY / "trials/crossbuild.json")),
        "first-failure cross-build prediction drift",
    )
    named("star8", base / "Star8", base / "print-inputs")
    print(motor_test(base / "Star8"))
    cable = named("rope", base / "RopeRetest", base / "rope-inputs")
    require(cable["dry_only"] and cable["physical_pass"] is None, "unsafe retest status")
    print(motor_test(base / "RopeRetest"))
    create(base / "evidence.html")
    print("Release accepted", flush=True)


if __name__ == "__main__":
    main()
