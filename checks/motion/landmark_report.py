"""Verify the blinded restart ledger. The policy never imports this evaluator."""

from __future__ import annotations

import argparse
import csv
import tempfile
from collections import Counter
from pathlib import Path
from random import Random

from checks.containment import accepted
from checks.motion.landmark_gate import GATE
from checks.motion.landmark_test import (
    ANGLES,
    ARMS,
    FIRST,
    RETRY,
    choices,
    lock,
    plan,
    usable,
)
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.event import check_proof
from forge.repair.landmark import decide
from forge.repair.span import ALLOWED, INITIAL, SPAN, draft


def verify_gate(gate):
    with tempfile.TemporaryDirectory() as tmp:
        require(gate.keys() == SPAN.keys(), "unknown layout")
        for name, proofs in gate.items():
            require(set(proofs) == set(map(str, ALLOWED)), "wrong branch coverage")
            for t, v in proofs.items():
                _, path = draft(name, int(t), Path(tmp) / name / t)
                check_proof(t, path, v)


def validate(row, item, action, gate):
    fixed = None if action == "trigger" else action
    if "skipped" in row:
        require(
            not row["held"] and (action is None or (fixed and not gate[str(fixed)]["passed"])),
            "unexpected skip",
        )
        return
    require(action is not None and row["fixed_ms"] == fixed, "incorrect arm")
    event = decide(item["span_mm"], item["crest_mm"], row["x"])
    require(event == row["event"] and event["frame"] + 1 == len(row["x"]), "changed or future observation")
    if event["reason"] != "incomplete":
        require(abs(row["at_s"] - event["frame"] * 0.125) < 0.001, "wrong optical clock")
    ms = fixed or event["brake_ms"]
    require(row["ms"] == ms, "unexpected timer")
    if ms is None:
        require(not row["held"] and not row["qualified"], "no action credited")
        return
    g = gate[str(ms)]
    require(g["sha256"] == row["design_sha256"] and row["qualified"] == g["passed"], "program mismatch")
    if not fixed:
        require(ms / 1000 - row["at_s"] >= 0.124, "no processing time")
    complete = not row["diverged"] and row["end_s"] >= 9.999
    if row["window"]:
        require(complete and row["goal_s"] is not None and row["goal_s"] <= 5.001, "spurious hold window")
    elif complete and row["goal_s"] is not None:
        require(row["goal_s"] > 4.999, "unreported hold window")
    if row["window"]:
        m = row["window"]
        require(
            len(m["edge_10hz_mm"]) == 51
            and m["samples"] == 501
            and abs(m["end_s"] - m["start_s"] - 5) < 0.001
            and m["worst_edge_mm"] <= min(m["edge_10hz_mm"]) + 0.0051,
            "missing hold samples",
        )
        require(
            m["brakes_in_time"]
            == (
                set(row["brakes"]) == {"motor_f", "motor_r"}
                and max(row["brakes"].values()) <= row["goal_s"] + 4
            ),
            "inconsistent brakes",
        )
    credit = bool(complete and usable(event, fixed) and row["qualified"] and accepted(row))
    require(credit == row["held"], "incorrect hold credit")
    if credit:
        require(min(row["brakes"].values()) >= ms / 1000 - 0.0001, "brake fired early")


def audit(first, retry=None):
    gate = read(GATE)
    verify_gate(gate)
    settings = plan()
    expected = lock()
    require(
        first["lock"] == expected and first["excluded"] == [] and first["runs"].keys() == settings.keys(),
        "incomplete first bank",
    )
    for key, item in settings.items():
        r = first["runs"][key]
        validate(r, item, INITIAL, gate[item["frame"]])
        require(r["actions"] == choices(r["x"], item["span_mm"], item["crest_mm"]), "first decision changed")
    bad = {k for k, v in first["runs"].items() if not v["held"]}
    if retry is None:
        return bad
    require(
        retry["lock"] == expected
        and retry["excluded"] == []
        and retry["first_sha256"] == sha(FIRST)
        and retry["runs"].keys() == bad,
        "unmatched failures or changed first result",
    )
    for key, group in retry["runs"].items():
        require(group.keys() == set(ARMS), "missing method")
        actions = first["runs"][key]["actions"]
        item = settings[key]
        for arm, row in group.items():
            validate(row, item, actions[arm], gate[item["frame"]])
        # All three arms have the same camera opportunity. Equality is required
        # before the earliest possible brake. After that, motion may diverge.
        actual = [r for r in group.values() if "skipped" not in r]
        n = min(min(len(r["x"]) for r in actual), min(((r["ms"] or 4050) + 124) // 125 for r in actual))
        require(len({tuple(r["x"][:n]) for r in actual}) == 1, "unmatched pre-brake pixels")
    return bad


def merge(stage, folder):
    result = None
    for angle in ANGLES:
        part = read(folder / f"landmark-{stage}-{angle}.json")
        rows = part.pop("runs")
        if result is None:
            result = {**part, "runs": {}}
        require(
            part == {k: v for k, v in result.items() if k != "runs"}
            and all(k.split("/")[0] == str(angle) for k in rows),
            "wrong simulation shard",
        )
        result["runs"].update(rows)
    dest = FIRST if stage == "first" else RETRY
    failed = audit(result) if stage == "first" else audit(read(FIRST), result)
    require(not dest.exists() or read(dest) == result, "attempt to replace a deposited result")
    if not dest.exists():
        save(dest, result)
    print("MERGED", dest.name, len(result["runs"]), len(failed), "first failures", sha(dest))


def ratio(n, d):
    return round(n / d, 6) if d else None


def totals(initial, runs, keys):
    counts = {}
    n = len(keys)
    start = [initial[k] for k in keys]
    fails = sum(not r["held"] for r in start)
    for arm in ARMS:
        attempted = [runs[k][arm] for k in keys if k in runs and "skipped" not in runs[k][arm]]
        rows = start + attempted
        solved = sum(r["held"] for r in rows)
        rescues = sum(r["held"] for r in attempted)
        crossed = sum(r["crossed"] for r in rows)
        require(solved == n - fails + rescues and solved <= crossed, "bad count")
        counts[arm] = {
            "starts": n,
            "first_holds": n - fails,
            "first_failures": fails,
            "retried": len(attempted),
            "rescued": rescues,
            "rescue_rate": ratio(rescues, fails),
            "held": solved,
            "attempts": len(rows),
            "attempts_per_success": ratio(len(rows), solved),
            "proxy_cost_per_success": ratio(4 * n + len(rows), 5 * solved),
            "new_builds": 0,
            "unsuccessful_builds": n - solved,
            "crossings": crossed,
            "crossings_without_a_credited_hold": crossed - solved,
            "approved_target_misses": sum(r["qualified"] and not r["held"] for r in rows),
            "solver_divergences": sum(r["diverged"] for r in rows),
            "missing_brakes": sum(len(r["brakes"]) != 2 for r in rows),
            "incomplete_windows_after_goal": sum(
                r["goal_s"] is not None and r["window"] is None for r in rows
            ),
            "retry_events": dict(Counter(r["event"]["reason"] for r in attempted)),
            "retry_deadlines": sum(arm == "live" and r["event"]["reason"] == "timeout" for r in attempted),
            "frames_consumed": sum(len(r["x"]) for r in rows),
        }
    return counts


def contrast(runs, other):
    changes = {k: int(v["live"]["held"]) - int(v[other]["held"]) for k, v in runs.items()}
    rng = Random("landmark-v1/bootstrap")
    draws = []
    groups = {a: [] for a in ANGLES}
    for a in ANGLES:
        for idx in range(16):
            d = [changes[k] for k in (f"{a}/{idx:02d}/{f}" for f in SPAN) if k in changes]
            groups[a].append((sum(d), len(d)))
    for _ in range(4096):
        batch = [rng.choice(g) for g in groups.values() for _ in g]
        num, den = map(sum, zip(*batch, strict=True))
        if den:
            draws.append(100 * num / den)
    draws.sort()
    interval = [round(draws[int(q * len(draws))], 3) for q in (0.025, 0.975)] if draws else None
    return {
        "other": other,
        "paired": len(runs),
        "live_only": list(changes.values()).count(1),
        "other_only": list(changes.values()).count(-1),
        "gain_pp": ratio(100 * sum(changes.values()), len(changes)),
        "valid_resamples": len(draws),
        "paired_interval_pp": interval,
    }


def run(out):
    first, retry = read(FIRST), read(RETRY)
    failed = audit(first, retry)
    initial = first["runs"]
    runs = retry["runs"]
    setting = plan()
    summary = {
        "scope": "Simulated ramp restarts. Same parts and filming budget. No operators or hardware.",
        "settings": 64,
        "layouts": len(SPAN),
        "first_failures": len(failed),
        "qualification_programs": len(SPAN) * len(ALLOWED),
        "physical_trials": 0,
        "totals": totals(initial, runs, list(initial)),
        "contrasts": [contrast(runs, o) for o in ("first_film", "unchanged")],
        "angle": {
            str(a): totals(initial, runs, [k for k, r in setting.items() if r["angle"] == a]) for a in ANGLES
        },
        "frame": {n: totals(initial, runs, [k for k, r in setting.items() if r["frame"] == n]) for n in SPAN},
    }
    save(out / "landmark.json", summary)
    with (out / "landmark.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "case",
                "angle",
                "setting",
                "frame",
                "mirrored",
                "crest_mm",
                "target_mm",
                "arm",
                "first_hold",
                "retry",
                "rescue",
                "hold",
                "first_event",
                "retry_event",
                "brake_ms",
                "qualified",
                "crossed",
                "diverged",
                "first_loss_s",
                "worst_edge_mm",
            ]
        )
        for key, item in setting.items():
            r0 = initial[key]
            for arm in ARMS:
                r = runs[key][arm] if key in failed else r0
                window = r.get("window") or {}
                w.writerow(
                    [
                        key,
                        item["angle"],
                        item["index"],
                        item["frame"],
                        int(item["mirrored"]),
                        item["crest_mm"],
                        item["line_mm"],
                        arm,
                        int(r0["held"]),
                        int(key in failed and "skipped" not in r),
                        int(key in failed and r["held"]),
                        int(r["held"]),
                        r0["event"]["reason"],
                        r["event"]["reason"] if key in failed and "event" in r else "",
                        r.get("ms"),
                        r.get("qualified"),
                        r.get("crossed"),
                        r.get("diverged"),
                        window.get("first_support_violation_s"),
                        window.get("worst_edge_mm"),
                    ]
                )
    print("LANDMARK", digest(summary), summary["contrasts"])
    return summary


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--merge", choices=("first", "retry"))
    cmd.add_argument("--out", type=Path, default=ROOT / "out/landmark-results")
    cmd.add_argument("--shards", type=Path)
    args = cmd.parse_args()
    if args.merge:
        require(args.shards is not None, "supply --shards")
        merge(args.merge, args.shards)
    else:
        run(args.out)
