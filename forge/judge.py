"""Exact-design checks through the stock runner. A missing dependency is never a pass."""

from __future__ import annotations

import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from .io import ROOT, require, sha


def official(path, bench, level, *, historical=None):
    """Run in a fresh interpreter so inherited overrides cannot change the judge."""
    command = [sys.executable, "-m", "forge.judge", str(Path(path).resolve()), bench, str(level)]
    if historical:
        command.append(historical)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("RB_", "CSIM_", "MUJOCO_"))}
    env.update(OPENBLAS_NUM_THREADS="1", MUJOCO_GL="disable", PYTHONDONTWRITEBYTECODE="1")
    result = subprocess.run(command, cwd=ROOT, env=env, text=True, capture_output=True, timeout=3700)
    if result.returncode:
        raise RuntimeError("Official simulator unavailable or failed: " + result.stderr[-1100:])
    report = json.loads(result.stdout.splitlines()[-1])
    check_binding(report, path, bench, level, historical)
    return report


def check_binding(report, path, bench, level, historical=None):
    require(
        report["sha256"] == sha(path) and report["course"] == f"{bench}_L{level}",
        "verdict does not describe this exact program, hardware and course",
    )
    require(
        report.get("historical") == historical and report["mujoco"] == "3.12.0", "wrong rules or simulator"
    )
    if report.get("passed"):
        require(
            report["validate"]["ok"]
            and not report["review_critical"]
            and report["plain"]["passed"]
            and not report["plain"].get("error")
            and len(report["nudges"]) == 2
            and {r["nudge"] for r in report["nudges"] if r["passed"] and not r.get("error")}
            == {"offset_1mm", "commands_50ms_late"},
            "incomplete official checks",
        )
    return report


def judge(path, bench, level, historical=None):
    from robobuilder.simulate import verdict
    from .evidence import REF, records

    params = ROOT / "robobuilder/sim/params/learned.json"
    rules, specs = {}, []
    from robobuilder.validate import printed_ids

    if not historical and printed_ids(str(path)):
        from .printable import SPEC, WHEEL, register

        require(printed_ids(str(path)) == [WHEEL], "unregistered print")
        register()
        specs = [str(SPEC)]
    if historical:
        case = records()[historical]
        require(
            sha(path) == case["design_sha256"] and (bench, level) == (case["bench"], case["level"]),
            "refusing historical rule override on a different design or course",
        )
        rules = case["rules"]
        specs = [str(REF / spec) for spec in case["specs"]]
    with tempfile.TemporaryDirectory(prefix="rb-check-") as scratch:
        result = verdict(
            str(path), bench, level, out_root=scratch, params=str(params), printed_specs=specs, rules=rules
        )
    result.update(
        sha256=sha(path),
        mujoco=importlib.metadata.version("mujoco"),
        params_sha256=sha(params),
        course=f"{bench}_L{level}",
        historical=historical,
    )
    return check_binding(result, path, bench, level, historical)


if __name__ == "__main__":
    print(
        json.dumps(
            judge(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else None),
            allow_nan=False,
        )
    )
