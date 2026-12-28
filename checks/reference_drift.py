"""Reproduce full historical verdicts, keeping disagreements separate from engine errors."""

from __future__ import annotations

import json
import os
import platform
import sys
from importlib.metadata import version
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.evidence import REF, records
from forge.io import ROOT, STUDY, digest, read, require, save, sha

HOME = STUDY / "reference"
PROBES = {"bumps-l1-opus": "plain", "wall-l1-opus": "offset_1mm"}


def cases():
    manifest = read(HOME / "quick.json")["verdicts"]
    cat = records()
    require(
        len(manifest) == len({r["task"] for r in manifest}) == 10,
        "incomplete quick sample",
    )
    for r in manifest:
        entry = cat[r["id"]]
        require(
            entry["agent"] == r["agent"]
            and r["task"] == entry["bench"] + "_L1"
            and entry["level"] == 1
            and not entry["specs"]
            and r["phase"] == "cross"
            and entry["sim_s"] == r["time_ref"]
            and entry["mass_g"] == r["mass_ref"]
            and r["mass_g"] == r["mass_ref"],
            "reference binding",
        )
    failed = {r["id"] for r in manifest if not r["reproduced"]}
    require(failed == PROBES.keys(), "unexpected subset")
    return {name: cat[name] for name in PROBES}


def compact(row):
    require(
        isinstance(row.get("passed"), bool)
        and not row.get("error")
        and row.get("time_s") is not None,
        "missing trajectory, do not treat as a physics failure",
    )
    return {k: row.get(k) for k in ("passed", "time_s", "max_progress", "failure")}


def rerun(out):
    os.environ.update(
        RB_MAX_PARALLEL_SIMS="3", CSIM_WALL_S="7200", RB_SIM_TIMEOUT_S="10800"
    )
    from robobuilder import courses, simulate
    from robobuilder.sim.csim import Params
    from robobuilder.sim.run import load_params

    param, path = load_params()
    require(
        sha(path) == sha(ROOT / "robobuilder/sim/params/learned.json"),
        "changed parameters",
    )
    runtime = {
        "arch": platform.machine(),
        "python": platform.python_version(),
        "model": next(
            (
                s.split(":", 1)[1].strip()
                for s in Path("/proc/cpuinfo").read_text().splitlines()
                if s.startswith("model name")
            ),
            "unreported",
        ),
        "dependencies": {k: version(k) for k in ("numpy", "mujoco", "scipy")},
        "params_sha256": sha(path),
        "seed": param.get("seed", Params.seed),
        "process_hash_seed": os.environ.get("PYTHONHASHSEED", "unspecified"),
    }
    require(runtime["seed"] == 0, "unexpected physics seed")
    print("REFERENCE_ENV", json.dumps(runtime), flush=True)
    results = {}
    for name, ref in cases().items():
        src = str(REF / ref["path"])
        key = PROBES[name]
        base = out / name
        v = simulate.verdict(
            src, ref["bench"], 1, rules=ref["rules"], out_root=str(base / "all")
        )
        require(
            v["validate"]["ok"] and not v["review_critical"], "static verdict changed"
        )
        trio = {
            "plain": compact(v["plain"]),
            **{q["nudge"]: compact(q) for q in v["nudges"]},
        }
        require(
            len(trio) == 3 and all(q["passed"] for q in trio.values()) == v["passed"],
            "missing check",
        )
        env = courses.rules_env(
            **{k: ref["rules"][k] for k in ("start_boards", "max_chains")}
        )
        env.update(dict(simulate.NUDGES).get(key, {}))
        env.update(PYTHONHASHSEED="117")
        repeated = compact(
            simulate.summary(
                simulate.run_retry(
                    src,
                    ref["bench"],
                    1,
                    env=env,
                    video=False,
                    out_dir=str(base / "probe"),
                )
            )
        )
        results[name] = {
            "design_sha256": sha(src),
            "rules": ref["rules"],
            "mass_g": v["validate"]["stats"]["mass_g"],
            "accepted": v["passed"],
            "checks": trio,
            "probe": key,
            "seed117": repeated,
        }
        print("REFERENCE_RESULT", json.dumps([name, results[name]]), flush=True)
    result = {"runtime": runtime, "verdicts": results}
    print("REFERENCE_DIGEST", digest(result), flush=True)
    save(out / "recheck.json", result)


if __name__ == "__main__":
    rerun(ROOT / "out/reference")
