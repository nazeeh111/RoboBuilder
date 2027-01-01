"""Compare a sealed probe on independent filmed designs. Never supply hold-out outcomes to a selector."""

from __future__ import annotations

import argparse
import csv
import itertools
import json
from pathlib import Path

from checks.motion.beam_record import deposit
from checks.motion.cause_observe import MEASURE, observe
from checks.motion.cause_probe import (
    BENCHES,
    CHECKS,
    GRID,
    HERE,
    PROBE,
    SEPARATE,
    lock,
)
from checks.motion.cause_recover import JOBS, LIMIT
from checks.motion.cause_select import DATA, check, inspect_grid, travel, validate
from forge.evidence import gallery
from forge.io import ROOT, STUDY, encode, read, require, save, sha
from forge.trials import joined, rope_lineage
from forge.viewer_export import VIEWER, encoded

RECOVERED = HERE / "reruns.json"
OTHER = HERE / "separate.json"
RESULTS = HERE / "results.json"
DETAIL = HERE / "designs.csv"
COMBINATIONS = ("original/original", "original/redesign", "redesign/original", "redesign/redesign")


# A failed first comparison stopped before serializing the sampled coordinates.
# A later audit repeat cannot undo that exclusion, even on an exact match.
INTERRUPTED = {("power60", "plain"): {"job_id": 164624438127, "crossed": True, "time_s": 14.61}}


def compare_prefix(before, rerun, label, test):
    require(
        before["failure"] == "wall-clock limit" and before["diverged"] and before["crossed"] is None,
        "the original trajectory was complete",
    )
    earlier, later = before["samples"], rerun["samples"]
    travel(rerun)
    require(
        len(earlier) == len(later) == 84 and all(a[0] == b[0] for a, b in zip(earlier, later, strict=True)),
        "rerun has a different clock",
    )
    errors = [max(abs(x - u), abs(y - v)) for (_, x, y), (_, u, v) in zip(earlier, later, strict=True)]
    abort = INTERRUPTED.get((label, test))
    return {
        "used": earlier == later and abort is None and not rerun["diverged"],
        "first_different_sample": next((i for i, e in enumerate(errors) if e), None),
        "max_abs_mm": round(max(errors), 5),
        "prior_mismatch": abort,
        "audit_crossed": rerun["crossed"],
        "audit_time_s": rerun["time_s"],
    }


def grid_records(retries):
    original = read(DATA)
    # The higher cap can complete the same trajectory only. Retain the original timeouts.
    expected = {
        (model, k, t)
        for model, group in original.items()
        for k, settings in group["runs"].items()
        for t, r in settings.items()
        if r["failure"] == "wall-clock limit"
    }
    require(set(retries) == JOBS.keys(), "missing time-limit reruns")
    used = set()
    comparisons = {}
    for label, (model, k) in JOBS.items():
        item = retries[label]
        require(
            item["source"] == sha(DATA) and item["job"] == label and item["wall_s"] == LIMIT, "wrong rerun"
        )
        require(set(item["rows"]) <= set(CHECKS), "unknown rerun")
        for t, new in item["rows"].items():
            before = original[model]["runs"][k][t]
            require(
                (model, k, t) in expected and (model, k, t) not in used,
                "unregistered rerun",
            )
            used.add((model, k, t))
            validate(new, before["design"], model, t)
            comparison = compare_prefix(before, new, label, t)
            comparisons[label + "/" + t] = comparison
            if comparison["used"]:
                original[model]["runs"][k][t] = new
    require(used == expected, "incomplete reruns")
    identities = inspect_grid(original)
    matrix = {}
    motions = {}
    for model in GRID:
        readings = matrix[model] = {}
        for k in COMBINATIONS:
            runs = original[model]["runs"][k]
            checks = [runs[t]["crossed"] for t in CHECKS]
            readings[k] = {
                "conditions": checks,
                "passed": checks.count(True),
                "missing": checks.count(None),
                "plain_cross_s": runs["plain"]["goal_s"],
                "plain_stop": runs["plain"]["failure"],
                "program_log": runs["plain"]["commands"],
                "physical_crossings": None,
            }
        series = travel(original[model]["runs"][COMBINATIONS[0]]["plain"])
        motions[model] = [round(v, 5) for v in series] if series else None
    evidence = rope_lineage()
    physical = {}
    for k, path in (("original", STUDY / "rope-verdict.json"), ("redesign", STUDY / "trials/retake.json")):
        combo = k + "/" + k
        ref = read(path)["verdict"]
        body = evidence[k]
        require(identities[combo] == ref["sha256"] == body["design_sha256"], "wrong filmed build")
        checks = original["released"]["runs"][combo]
        nudge = {v["nudge"]: v for v in ref["nudges"]}
        for t, prior in zip(
            CHECKS, (ref["plain"], nudge["offset_1mm"], nudge["commands_50ms_late"]), strict=True
        ):
            require(
                checks[t]["crossed"] == prior["passed"] and checks[t]["time_s"] == prior["time_s"],
                "released reference drift",
            )
        actual = [v["crossed"] for v in body["trials"]]
        require(len(actual) == 3 and all(type(t) is bool for t in actual), "incomplete original evidence")
        physical[k] = {
            "trials": actual,
            "file_sha256": identities[combo],
            "pieces": body["n_pieces"],
            "mass_g": body["mass_g"],
            "loops": body["loops"],
            "sim_id": body["sim_id"],
        }
        for panel in matrix.values():
            panel[combo]["physical_crossings"] = sum(actual)
    matches = [
        key
        for key, panel in matrix.items()
        if all(
            not panel[combo]["missing"] and panel[combo]["passed"] == panel[combo]["physical_crossings"]
            for combo in (COMBINATIONS[0], COMBINATIONS[-1])
        )
    ]
    # A display of conflicting predictions conditional on BOTH known labels.
    # These models have no route to the original-only selector.
    conflicts = {}
    for combo in COMBINATIONS[1:3]:
        conflicts[combo] = {
            key: matrix[key][combo]["passed"] for key in matches if matrix[key][combo]["missing"] == 0
        }
    return {
        "matches_both_counts": matches,
        "unbuilt_predictions_given_matches": conflicts,
        "motor_and_body": matrix,
        "hardware": physical,
        "plain_travel": motions,
        "total_simulations": len(GRID) * len(CHECKS) * len(COMBINATIONS),
        "reruns": len(used),
        "prefix_checks": comparisons,
        "earlier_aborts": len(INTERRUPTED),
        "completed_timeouts": sum(v["used"] for v in comparisons.values()),
        "missing": sum(x["missing"] for v in matrix.values() for x in v.values()),
    }


def score(rows, model):
    good = [r for r in rows if r[model] is not None]
    positives = [r for r in good if r[model]]
    false = sum(not v["crossed"] for v in positives)
    missed = sum(r["crossed"] and not r[model] for r in good)
    return {
        "coverage": len(good),
        "n": len(rows),
        "predicted_passes": len(positives),
        "false_passes": false,
        "false_pass_fraction": round(false / len(positives), 6) if positives else None,
        "missed_crossings": missed,
        "correct": len(good) - false - missed,
    }


def comparison(ledger, choice):
    cases = read(SEPARATE)
    key = choice["probe"]
    require(set(ledger) == set(BENCHES), "incomplete simulation groups")
    rows = []
    index = read(STUDY / "trials/index.json")
    reference = joined(index)[0]
    fingerprint = lock()
    for group in BENCHES:
        entry = ledger[group]
        require(
            entry["bench"] == group
            and entry["lock"] == fingerprint
            and entry["receipt"] == sha(PROBE)
            and entry["runs"].keys() == {k for k, v in cases.items() if v["bench"] == group},
            "different assignment",
        )
        for name, v in sorted(entry["runs"].items()):
            require(set(v) == {"released", key}, "mismatched models")
            assignment = cases[name]
            for m, r in v.items():
                validate(r, assignment["sha256"], m, "plain")
            # Attach the labelled, exact first try only after both predictions are fixed.
            base = reference[name]
            trials = [t for t in index["trials"] if t.get("path") == base["path"] and t["recorded_try"] == 0]
            require(
                len(trials) == 1
                and trials[0]["identity"]
                and trials[0]["label"] == base["first"]
                and base["match"] == "byte"
                and base["early_overlap"] == 0
                and index["designs"][base["path"]]["design_sha256"] == assignment["sha256"],
                "wrong first trial",
            )
            rows.append(
                {
                    "case": name,
                    "obstacle": group,
                    "design_sha256": assignment["sha256"],
                    "try_zero_sha256": trials[0]["clip"],
                    "crossed": base["first"] == "pass",
                    "released": v["released"]["crossed"],
                    "probe": v[key]["crossed"],
                    "released_reason": v["released"]["failure"],
                    "probe_reason": v[key]["failure"],
                }
            )
    require(
        len(rows) == len(cases) == len({r["try_zero_sha256"] for r in rows}), "duplicate or absent recording"
    )
    shared = [r for r in rows if r["released"] is not None and r["probe"] is not None]
    counts = {}
    for name in BENCHES:
        a = [r for r in shared if r["obstacle"] == name]
        counts[name] = {m: score(a, m) for m in ("released", "probe")}

    def change(groups):
        n = sum(counts[g]["released"]["n"] for g in groups)
        delta = sum(counts[g]["probe"]["correct"] - counts[g]["released"]["correct"] for g in groups)
        return round(100 * delta / n, 4) if n else None

    draws = sorted(
        d for block in itertools.product(BENCHES, repeat=len(BENCHES)) if (d := change(block)) is not None
    )
    # Allow every incompatible or missing solver outcome to go either way.
    # Whole-cohort bounds do not require missing-at-random assumptions.
    limits = {}
    for m in ("released", "probe"):
        correct = sum(r[m] == r["crossed"] for r in rows)
        limits[m] = [correct, correct + sum(r[m] is None for r in rows)]
    result = {
        "correct_bounds": limits,
        "difference_bounds_pp": [
            round(100 * (limits["probe"][j] - limits["released"][1 - j]) / len(rows), 4) for j in (0, 1)
        ],
        "prevented_false_passes": [
            r["case"] for r in shared if not r["crossed"] and r["released"] and not r["probe"]
        ],
        "units": "One attempt numbered zero for each verified hardware and program file",
        "assigned": len(rows),
        "paired": len(shared),
        "actual_passes": sum(r["crossed"] for r in rows),
        "new_misses": [r["case"] for r in shared if r["crossed"] and r["released"] and not r["probe"]],
        "gained": [r["case"] for r in shared if r["released"] != r["crossed"] == r["probe"]],
        "lost": [r["case"] for r in shared if r["probe"] != r["crossed"] == r["released"]],
        "excluded": [r["case"] for r in rows if r not in shared],
        "models": {m: score(rows, m) for m in ("released", "probe")},
        "paired_by_obstacle": counts,
        "paired_difference_pp": change(BENCHES),
        "resamples": len(draws),
        "paired_interval_pp": [draws[int(q * len(draws))] for q in (0.025, 0.975)] if draws else None,
    }
    return rows, result


def evaluate(retries, ledger):
    choice = check()
    fits = choice["fits"]
    grid = grid_records(retries)
    rows, independent = comparison(ledger, choice)
    probe = choice["probe"]
    issues = []
    if not fits:
        issues.append("No tested model matched the original travel and failure criteria.")
    if choice["observation"]["small_motion"] is None:
        issues.append("The two image tracks did not cover all seven seconds together.")
    redesign = grid["motor_and_body"][probe]["redesign/redesign"]
    if redesign["missing"]:
        issues.append("The redesign lacks a complete set of matching trajectories under this probe.")
    elif redesign["passed"] != 3:
        issues.append("The probe did not preserve three simulated passes for the recorded redesign.")
    if independent["excluded"]:
        issues.append("Some comparison files lack a paired solver result.")
    if (independent["paired_difference_pp"] or 0) <= 0:
        issues.append("The probe did not improve accuracy on the separate designs.")
    if independent["new_misses"]:
        issues.append("The probe missed additional observed crossings.")
    return rows, {
        "probe": probe,
        "status": choice["model_status"],
        "installed": False,
        "recommendation": "Keep the simulator. Request a measurement."
        if issues
        else "Consider another independent test.",
        "reasons": issues,
        "comparison": independent,
        **grid,
        "unbuilt": "Both motor-swap combinations are simulated only. No historical label applies.",
        "physical_trials_performed": 0,
    }


def merge(folder):
    retries = {k: read(folder / ("cap-" + k + ".json")) for k in JOBS}
    ledger = {k: read(folder / ("other-" + k + ".json")) for k in BENCHES}
    evaluate(retries, ledger)
    for p, v in ((RECOVERED, retries), (OTHER, ledger)):
        deposit(p, encode(v) + b"\n")


def report(out):
    rows, data = evaluate(read(RECOVERED), read(OTHER))
    save(out / RESULTS.name, data)
    with (out / DETAIL.name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for p in (RESULTS, DETAIL):
        if p.exists():
            require((out / p.name).read_bytes() == p.read_bytes(), "changed analysis " + p.name)
    print("ORIGINAL", data["probe"], data["status"], "missing", data["missing"])
    print(
        "COMPARISON",
        data["comparison"]["models"],
        data["comparison"]["paired_difference_pp"],
        data["comparison"]["paired_interval_pp"],
    )
    return data, rows


def contents(out):
    """A public offline reader. No footage, local paths, or user-added files."""
    from checks.motion.distribution import licenses

    return {
        **licenses(),
        "OFL.txt": (VIEWER / "fonts/OFL.txt").read_bytes(),
        **{k: (out / k).read_bytes() for k in ("index.html", RESULTS.name, DETAIL.name, "sensitivity.json")},
        **{p.name: p.read_bytes() for p in (PROBE, MEASURE, HERE / "PLAN.md")},
    }


def investigation(out, site=None, bundle=None):
    require(not out.exists() and not out.is_symlink(), "use a new investigation directory")
    if bundle:
        require(
            not bundle.exists() and not bundle.is_symlink() and bundle.suffix == ".zip", "use a new zip file"
        )
    measurement = observe(gallery(site), out / "observed.json") if site else read(MEASURE)
    from checks.motion import cause_limit_report

    data, rows = report(out)
    body = {
        "sensitivity": cause_limit_report.report(out),
        "results": data,
        "designs": rows,
        "camera": measurement["movement"],
        "fresh": bool(site),
        "nomination": read(PROBE),
    }
    page = (ROOT / "checks/motion/investigate.html").read_text()
    for tag, font in (("SANS", "PlexSans.ttf"), ("MONO", "PlexMono.ttf")):
        page = page.replace("@" + tag + "@", encoded((VIEWER / "fonts" / font).read_bytes()))
    page = page.replace("@OFL@", (VIEWER / "fonts/OFL.txt").read_text())
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    (out / "index.html").write_text(page.replace("@DATA@", text))
    if bundle:
        from checks.motion.distribution import archive, unpack

        files = contents(out)
        require(not bundle.exists(), "keep archive separate from the outputs")
        bundle.parent.mkdir(exist_ok=True, parents=True)
        archive(bundle, files)
        require(unpack(bundle) == files, "different archive")
        print("OFFLINE", bundle, sha(bundle))
    print(data["recommendation"])
    print(out / "index.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "out/investigate")
    parser.add_argument("--gallery", type=Path)
    parser.add_argument("--merge", type=Path)
    a = parser.parse_args()
    if a.merge:
        merge(a.merge)
    investigation(a.out, a.gallery)
