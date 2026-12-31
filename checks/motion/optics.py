"""Score marker-free decisions and the separate wheel intervention. Never imported by a controller."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path
from random import Random

from checks.motion import (
    beam_gallery,
    beam_record,
    beam_test,
    height,
    mount_record,
    mount_test,
)
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.mount import METHODS


def ratio(n, d):
    return round(n / d, 6) if d else None


def method_cost(action):
    return int(action in ("fixed", "wheels", "shift")), int(action in ("timing", "bare", "red", "wheels"))


def camera(rows, key):
    report = Counter()
    deviations = []
    for r in rows:
        actual = r["midpoint_frame"]
        e = r[key]
        if e["reason"] == "crossing":
            if actual is None:
                report["unmatched"] += 1
            else:
                deviations.append(e["frame"] - actual)
        elif actual is None:
            report["both_absent"] += 1
        else:
            report["missed"] += 1
    return {
        "trials": len(rows),
        "matched_events": len(deviations),
        "missed": report["missed"],
        "unmatched": report["unmatched"],
        "both_absent": report["both_absent"],
        "signed_frame_difference": dict(Counter(map(str, deviations))),
        "within_one": sum(abs(x) <= 1 for x in deviations),
        "mean_absolute_frames": ratio(sum(map(abs, deviations)), len(deviations)),
    }


def table(starts, retries, arm, method):
    effects = {}
    for key, v in starts.items():
        action = None
        r = None
        if key in retries:
            candidate = retries[key][arm]
            if "omitted" not in candidate:
                r = candidate
                action = v["actions"][arm]
        added, read_cost = method_cost(action)
        rescued = bool(r and height.held(r, method))
        final = v["held"] or rescued
        effects[key] = {
            "first_failure": int(not v["held"]),
            "first_pass": int(v["held"]),
            "retry": int(r is not None),
            "success": int(final),
            "rescued": int(rescued),
            "new_builds": added,
            "unsuccessful": 1 + added - int(final),
            "failed_changes": int(added and not rescued),
            "extra_cameras": read_cost,
            "charged": 10 + 8 * added + 2 * int(r is not None) + read_cost,
        }
    return effects


def counts(effects, starts, retries, arm, keys):
    counters = Counter()
    for k in keys:
        counters.update(effects[k])
    g = dict(counters)
    solved = g["success"]
    attempted = [retries[k][arm] for k in keys if effects[k]["retry"]]
    all_rows = [starts[k] for k in keys] + attempted
    crosses = sum(v["crossed"] for v in all_rows)
    require(g["first_pass"] + g["rescued"] == solved <= crosses, "bad credit")
    require(g["unsuccessful"] == len(keys) - solved + g["new_builds"], "assembly accounting")
    return {
        **g,
        "starts": len(keys),
        "attempts": len(all_rows),
        "omitted": g["first_failure"] - len(attempted),
        "rescue_rate": ratio(g["rescued"], g["first_failure"]),
        "attempts_per_hold": ratio(len(all_rows), solved),
        "total_cost": g["charged"] / 10,
        "cost_per_hold": ratio(g["charged"], 10 * solved),
        "cost_without_camera_per_hold": ratio(g["charged"] - g["extra_cameras"], 10 * solved),
        "crossed": crosses,
        "crossed_without_hold": crosses - solved,
        "retry_crossings_without_hold": sum(v["crossed"] for v in attempted) - g["rescued"],
        "retry_no_timer": sum(v["ms"] is None for v in attempted),
        "divergences": sum(v["diverged"] for v in all_rows),
        "retry_breaks": sum((v["failure"] or "").startswith("broke") for v in attempted),
        "retry_clocks_ms": dict(Counter(str(v["ms"]) for v in attempted if v["ms"] is not None)),
    }


def contrast(effects, methods, meta, name):
    a, b = methods
    results = []
    groups = {}
    for key, i in meta.items():
        j = i["index"]
        f = effects[a][key]
        g = effects[b][key]
        d = [
            f["rescued"] - g["rescued"],
            f["first_failure"],
            f["unsuccessful"] - g["unsuccessful"],
            f["charged"] - g["charged"],
            f["new_builds"] - g["new_builds"],
        ]
        if d[1]:
            results.append([key, d[0]])
        value = groups.setdefault(i["angle"], {}).setdefault(j, [0] * 5)
        for k, t in enumerate(d):
            value[k] += t
    areas = [list(panel.values()) for panel in groups.values()]
    rng = Random(name + "-paired-v1")
    samples = []
    for _ in range(4096):
        block = [rng.choice(x) for x in areas for _ in x]
        wins, n, waste, price, builds = map(sum, zip(*block, strict=True))
        if n:
            samples.append((100 * wins / n, waste, price / 10, builds))

    def interval(i):
        z = sorted(row[i] for row in samples)
        return [round(z[int(q * len(z))], 3) for q in (0.025, 0.975)] if z else None

    return {
        "a": a,
        "b": b,
        "only_a": [k for k, d in results if d == 1],
        "only_b": [k for k, d in results if d == -1],
        "difference_pp": ratio(100 * sum(v for _, v in results), len(results)),
        "paired_rescue_pp": interval(0),
        "paired_unsuccessful_count": interval(1),
        "paired_total_cost": interval(2),
        "paired_new_build_count": interval(3),
        "valid_samples": len(samples),
    }


def grade(starts, retry, meta, arms, pairs, name, method):
    effects = {a: table(starts, retry, a, method) for a in arms}

    def totals(keys):
        return {a: counts(effects[a], starts, retry, a, keys) for a in arms}

    result = {
        "totals": totals(list(starts)),
        "angles": {
            str(t): totals([k for k, v in meta.items() if v["angle"] == t])
            for t in sorted({v["angle"] for v in meta.values()})
        },
        "frames": {
            f: totals([k for k, v in meta.items() if v["frame"] == f])
            for f in sorted({v["frame"] for v in meta.values()})
        },
        "comparisons": [contrast(effects, p, meta, name) for p in pairs],
    }
    if name == "mount":
        solutions = {}
        for k in retry:

            def solved(a, k=k):
                return bool(effects[a][k]["rescued"])

            software = [a for a in ("repeat", "direct", "lower", "timing") if solved(a)]
            switched = [a for a in ("fixed", "wheels") if solved(a)]
            solutions[k] = {
                "unchanged_assembly": software,
                "move_rear": solved("shift"),
                "wheel_changes": switched,
                "changed_despite_software_win": bool(effects["conditional"][k]["new_builds"] and software),
                "only_wheels": bool(switched and not software and not solved("shift")),
            }
        result["solutions"] = solutions
        result["any_unchanged_assembly"] = sum(bool(v["unchanged_assembly"]) for v in solutions.values())
        result["unnecessary_changes"] = sum(v["changed_despite_software_win"] for v in solutions.values())
        result["only_wheels"] = sum(v["only_wheels"] for v in solutions.values())
    return result, effects


def run(out, group):
    mount = group == "mount"
    exp = mount_test if mount else beam_test
    meta = exp.plan()
    first, retry = read(exp.FIRST), read(exp.RETRY)
    validate = mount_record.audit if mount else beam_record.check
    validate("first", first)
    validate("retry", retry)
    starts, runs = first["runs"], retry["runs"]
    require(runs.keys() == {k for k, r in starts.items() if not r["held"]}, "different failures")
    arms = METHODS if mount else beam_test.ARMS
    combos = (
        [("conditional", a) for a in ("timing", "wheels", "fixed", "direct", "lower", "shift", "repeat")]
        if mount
        else [("bare", a) for a in ("first", "red", "repeat", "direct")]
    )
    methods = height.METHODS if mount else ("original",)
    result = {
        "scope": "Custom simulation only. No physical trials.",
        "physical_trials": 0,
        "physical_result": None,
        "first": sha(exp.FIRST),
        "retry": sha(exp.RETRY),
        "settings": len({k.rsplit("/", 1)[0] for k in meta}),
        "settings_with_failures": len({k.rsplit("/", 1)[0] for k in runs}),
        "runs_executed": len(starts)
        + sum(len({digest(v) for v in starts[k]["actions"].values() if v is not None}) for k in runs),
        "first_divergences": sum(r["diverged"] for r in starts.values()),
        "first_breaks": sum((r["failure"] or "").startswith("broke") for r in starts.values()),
        "first_events": dict(Counter(v["event" if mount else "bare"]["reason"] for v in starts.values())),
    }
    if mount:
        control = read(exp.REFERENCE)
        validate("reference", control)
        result["reference"] = sha(exp.REFERENCE)
        result["unconditional_reference"] = {
            s: {
                m: sum(height.held(v, m) for k, v in control["runs"].items() if k.startswith(s + "/"))
                for m in methods
            }
            for s in sorted({k.rsplit("/", 1)[0] for k in control["runs"]})
        }
        require(
            all(height.held(r, m) == r["held"] for m in methods for r in starts.values()),
            "different first failure cohorts. Do not pool",
        )
    else:
        beam_gallery.assess(read(beam_gallery.RESULT))
        result["first_detection"] = {k: camera(list(starts.values()), k) for k in ("bare", "red")}
        result["live_detection"] = {k: camera([v[k] for v in runs.values()], k) for k in ("bare", "red")}
        result["same_live_command"] = sum(
            v["bare"]["ms"] == v["red"]["ms"] and v["bare"]["ms"] is not None for v in runs.values()
        )
        result["same_verdict"] = sum(v["bare"]["held"] == v["red"]["held"] for v in runs.values())
    out.mkdir(parents=True, exist_ok=True)
    with (out / (group + ".csv")).open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "case",
                "arm",
                "initial_hold",
                "first_event",
                "first_detect_frame",
                "retry",
                "action",
                "live",
                "new_build",
                "issued_ms",
                "first_fired_s",
                "last_fired_s",
                "camera_event",
                "camera_frame",
                "crossed",
                "diverged",
                "failure",
                "lost_support_s",
                "worst_edge_mm",
                "final_min_height_mm",
                "final_max_height_mm",
                "final_range_mm",
                "charged_tenths",
                "original_hold",
                "relative_hold",
                "tight_hold",
                "poses_sha256",
            ]
        )
        for k, s in starts.items():
            e = s["event" if mount else "bare"]
            for a in arms:
                row = runs[k][a] if k in runs else s
                issued = k in runs and "omitted" not in row
                act = s["actions"][a] if issued else None
                changed, live = method_cost(act)
                obs = row.get("event" if mount else "red" if a == "red" else "bare") or {}
                win = row.get("window") or {}
                brakes = (row.get("brakes") or {}).values()
                w.writerow(
                    [
                        k,
                        a,
                        int(s["held"]),
                        e["reason"],
                        e["frame"],
                        int(issued),
                        act,
                        live,
                        changed,
                        row.get("ms"),
                        min(brakes, default=None),
                        max(brakes, default=None),
                        obs.get("reason"),
                        obs.get("frame"),
                        row.get("crossed"),
                        row.get("diverged"),
                        row.get("failure"),
                        win.get("first_support_violation_s"),
                        win.get("worst_edge_mm"),
                        win.get("last_min_height_mm"),
                        win.get("last_max_height_mm"),
                        win.get("last_range_mm"),
                        10 + 2 * int(issued) + 8 * changed + live,
                        int(row["held"]),
                        int(height.held(row, "relative")) if mount else "",
                        int(height.held(row, "tight")) if mount else "",
                        row.get("poses"),
                    ]
                )
    for m in methods:
        summary, _ = grade(starts, runs, meta, arms, combos, group, m)
        result[m] = summary
        print(
            group,
            m,
            [(a, t["rescued"], t["new_builds"], t["unsuccessful"]) for a, t in summary["totals"].items()],
        )
        print("primary", summary["comparisons"][0])
    save(out / (group + "-results.json"), result)
    print(group, digest(result))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "out/optics")
    p.add_argument("--group", choices=("beam", "mount"))
    a = p.parse_args()
    for group in [a.group] if a.group else ("beam", "mount"):
        run(a.out, group)
