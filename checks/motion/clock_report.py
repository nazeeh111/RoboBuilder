"""Reconstruct the clock controls, check the sealed starts and score the two populations separately."""

from __future__ import annotations

import argparse
import csv
import math
from collections import Counter
from pathlib import Path

from checks.motion.clock_test import (
    ADDED,
    ARMS,
    FIRST,
    GRADES,
    LIVE,
    PRIOR,
    RETRO,
    choose,
    freeze,
    jobs,
    retrospective,
    settings,
    within,
)
from checks.motion.slope_gate import FRAMES, GATE, INITIAL, SLOPES
from checks.motion.slope_report import audit as audit_prior
from checks.motion.slope_report import (
    check_observation,
    contrast,
    divide,
    identities,
    verify_gate,
)
from checks.motion.slope_test import RETRY as OLD
from checks.motion.slope_test import library
from forge.io import ROOT, digest, encode, read, require, save, sha


def audit(stage, data):
    g = read(GATE)
    ids = identities()
    verify_gate(g, ids)
    retro = stage == "clock-retro"
    require(data["lock"] == freeze(retro), "changed run conditions")
    items = settings(retro)
    if stage == "clock-first":
        require(data["runs"].keys() == items.keys(), "incomplete starts")
        for k, i in items.items():
            v = data["runs"][k]
            check_observation(v, i, INITIAL, ids)
            bank = library(g, i["frame"], i["s"])
            require(v["actions"] == choose(i, v["x"], bank), "wrong first choices")
        return
    src = RETRO if retro else FIRST
    picks = read(src)
    if retro:
        require(picks == retrospective(), "retrospective replay changed")
        initial = read(PRIOR)["runs"]
    else:
        audit("clock-first", picks)
        initial = picks["runs"]
    failed = {k for k, v in initial.items() if not v["held"]}
    require(data["first_sha256"] == sha(src) and data["runs"].keys() == failed, "unmatched trials")
    for key, group in data["runs"].items():
        opts = picks["runs"][key] if retro else picks["runs"][key]["actions"]
        require(group.keys() == opts.keys() == set(ADDED if retro else ARMS), "incomplete options")
        cache = {}
        series = []
        for arm, v in group.items():
            act = opts[arm]
            if arm == "first" and act is None:
                require(v == {"held": False, "omitted": "no timely first-film slot"}, "missed deadline")
                continue
            check_observation(v, items[key], act, ids)
            require(cache.setdefault(digest(act), v) == v, "duplicate policy differs")
            if "omitted" not in v:
                series.append(v)
        require(bool(series), "no attempt")
        before = min(min(len(r["x"]), math.ceil((r["ms"] or 4050) / 125)) for r in series)
        require(len({tuple(r["x"][:before]) for r in series}) == 1, "different pre-brake pixels")


def merge(stage, folder):
    result = None
    for job in jobs(stage):
        page = read(folder / f"{stage}-{job}.json")
        rows = page.pop("runs")
        if result is None:
            result = {**page, "runs": {}}
        items = settings(stage == "clock-retro")
        require(
            page == {k: v for k, v in result.items() if k != "runs"}
            and all(k in items and within(stage, job, items[k]) for k in rows)
            and result["runs"].keys().isdisjoint(rows),
            "wrong or repeated batch",
        )
        result["runs"].update(rows)
    audit(stage, result)
    dest = GRADES.get(stage, FIRST)
    require(not dest.exists() or read(dest) == result, "refusing to overwrite a deposit")
    if not dest.exists():
        with dest.open("xb") as f:
            f.write(encode(result) + b"\n")
    print("VERIFIED", dest.name, sha(dest), len(result["runs"]), "cases")
    if stage == "clock-first":
        print("First failures", sum(not v["held"] for v in result["runs"].values()))


def totals(starts, runs, keys):
    n = len(keys)
    initial = [starts[k] for k in keys]
    failed = [k for k in keys if k in runs]
    data = {}
    for arm in ARMS:
        batch = [runs[k][arm] for k in failed]
        retry = [r for r in batch if "omitted" not in r]
        rows = initial + retry
        live = len(retry) if arm in LIVE else 0
        wins = sum(r["held"] for r in retry)
        solved = n - len(failed) + wins
        count = len(rows)
        price = 8 * n + 2 * count
        require(solved == sum(r["held"] for r in rows), "credit mismatch")
        data[arm] = {
            "cases": n,
            "failures": len(failed),
            "holds": solved,
            "rescues": wins,
            "per_failure": divide(wins, len(failed)),
            "missed_cases": n - solved,
            "retried": len(retry),
            "additional_cameras": live,
            "omissions": dict(Counter(r["omitted"] for r in batch if "omitted" in r)),
            "timer_ms": dict(Counter(str(r["ms"]) for r in retry)),
            "events": dict(Counter(r["event"]["reason"] for r in retry)),
            "missing_timer": sum(r["ms"] is None for r in retry),
            "attempts": count,
            "attempts_per_hold": divide(count, solved),
            "new_assemblies": 0,
            "total": price / 10,
            "with_camera": (price + live) / 10,
            "cost_per_hold": divide(price, 10 * solved),
            "cost_per_hold_with_camera": divide(price + live, 10 * solved),
            "diverged": sum(r["diverged"] for r in rows),
            "crossed": sum(r["crossed"] for r in rows),
            "crossed_without_hold": sum(r["crossed"] and not r["held"] for r in rows),
            "retry_crossings_without_hold": sum(r["crossed"] and not r["held"] for r in retry),
            "support_lost": sum(
                (r["window"] or {}).get("first_support_violation_s") is not None for r in rows
            ),
            "timer_rejected_on_stock": sum(
                runs[k][arm].get("ms") is not None
                and runs[k][arm]["ms"] not in starts[k]["actions"]["stock_crossed"]
                for k in failed
            ),
        }
    return data


def historical_difference(current, earlier):
    """Report last-place differences on independent reruns of an identical schedule.

    Keep decisions, clocks, support, outcomes and all threshold comparisons
    exact. Permit a single last printed unit (0.00001 mm) on final wheel
    centres, final edge clearance and final travel. Report each separately.
    """
    from decimal import Decimal

    if current == earlier:
        return []
    a, b = current.get("window"), earlier.get("window")
    require(a and b and {**current, "window": b} == earlier, "changed historical trajectory")
    permitted = ("last_centres_mm", "final_edge_mm", "last_range_mm")
    require((a["last_range_mm"] <= 3) == (b["last_range_mm"] <= 3), "changed stability verdict")
    require({**a, **{k: b[k] for k in permitted}} == b, "changed support or hold criterion")
    differences = []
    for field in permitted:
        p, q = a[field], b[field]
        if field == "last_centres_mm":
            require(len(p) == len(q) == 4 and all(len(v) == 3 for v in [*p, *q]), "missing wheel centre")
            pairs = [
                (f"{i}.{j}", u, v)
                for i, (x, y) in enumerate(zip(p, q, strict=True))
                for j, (u, v) in enumerate(zip(x, y, strict=True))
            ]
        else:
            pairs = [("", p, q)]
        for index, u, v in pairs:
            if u != v:
                require(
                    abs(Decimal(str(u)) - Decimal(str(v))) <= Decimal("0.00001"),
                    "different final position on identical schedule",
                )
                differences.append({"field": field + ("." + index if index else ""), "new": u, "original": v})
    return differences


def compare_history(new, previous, actions):
    """Check every new arm against *each* matching original schedule.

    Counts describe logical arms. Do not give a repeated action extra
    weight when computing the number of distinct programs or executions.
    """
    comparisons = Counter()
    pairs, executions = set(), set()
    differences = {}
    for k, additions in new.items():
        earlier = previous[k]
        for a, x in additions.items():
            if "omitted" in x:
                continue
            group = []
            for arm, y in earlier.items():
                if "omitted" in y:
                    continue
                cut = min(len(x["x"]), len(y["x"]), math.ceil(min(x["ms"] or 4050, y["ms"] or 4050) / 125))
                require(x["x"][:cut] == y["x"][:cut], "different historical restart")
                if x["ms"] is not None and x["ms"] == y["ms"]:
                    group.append(arm)
            if not group:
                continue
            pairs.add((k, x["ms"]))
            executions.add((k, digest(actions[k][a])))
            y = earlier[group[0]]
            require(all(earlier[m] == y for m in group), "original equal clocks had different results")
            name = k + "/" + a
            if x == y:
                comparisons["exact"] += 1
                continue
            u, v = x["window"], y["window"]
            require(u and v and {**x, "window": v} == y, "different trigger, brake or outcome")
            loss = v["first_support_violation_s"]
            if loss is None:
                changes = historical_difference(x, y)
                comparisons["last_unit"] += 1
                differences[name] = {"prior_arms": group, "kind": "last_unit", "changes": changes}
                continue
            # A fall ends this task. Check the complete recorded summary through
            # the loss. Separate the resulting post-loss contact discrepancies.
            for field in [
                "start_s",
                "end_s",
                "samples",
                "brakes_in_time",
                "first_support_violation_s",
                "first_front_overrun_s",
            ]:
                require(u[field] == v[field], "different recorded loss or hold interval")
            require(not x["held"] and not y["held"], "credited after a fall")
            seq = [
                (round(v["start_s"] + 0.1 * i, 5), s, t)
                for i, (s, t) in enumerate(zip(u["edge_10hz_mm"], v["edge_10hz_mm"], strict=True))
                if s != t
            ]
            require(seq and seq[0][0] > loss, "changed edge record before first loss")
            m = max(
                round(abs(i - j), 5)
                for left, right in zip(u["last_centres_mm"], v["last_centres_mm"], strict=True)
                for i, j in zip(left, right, strict=True)
            )
            differences[name] = {
                "prior_arms": group,
                "kind": "post_loss",
                "first_loss_s": loss,
                "first_different_saved_edge_s": seq[0][0],
                "max_final_coordinate_difference_mm": m,
                "original_min_mm": v["worst_edge_mm"],
                "new_min_mm": u["worst_edge_mm"],
                "changed_window_fields": sorted(q for q in v if u[q] != v[q]),
            }
            comparisons["post_loss"] += 1
    return {
        "logical_comparisons": sum(comparisons.values()),
        "by_kind": dict(comparisons),
        "new_executions": len(executions),
        "case_timer_pairs": len(pairs),
        "differences": differences,
    }


def report(stage, out):
    retro = stage == "clock-retro"
    data = read(GRADES[stage])
    audit(stage, data)
    settings_used = settings(retro)
    first = read(PRIOR if retro else FIRST)["runs"]
    runs = data["runs"]
    picks = read(RETRO if retro else FIRST)["runs"]
    controllers = {k: picks[k] if retro else picks[k]["actions"] for k in runs}
    fresh = sum(len({digest(v) for v in p.values() if v}) for p in controllers.values())
    historical = None
    if retro:
        old_data = read(OLD)
        audit_prior(read(PRIOR), old_data)
        old = old_data["runs"]
        require(old.keys() == runs.keys(), "different case sample")
        historical = compare_history(runs, old, controllers)
        for k, v in runs.items():
            v.update({a: old[k][a] for a in ARMS if a not in ADDED})
    contrasts = [
        ("actual_crossed", "all"),
        ("actual_held", "actual_crossed"),
        ("actual_crossed", "stock_crossed"),
        ("actual_held", "centre"),
        ("actual_held", "first"),
        ("actual_held", "direct"),
        ("actual_held", "unchanged"),
        ("centre", "first"),
        ("centre", "direct"),
        ("all", "stock_crossed"),
        # Descriptive contrasts added after seeing the primary comparison.
        *((a, b) for a in ("actual_crossed", "all") for b in ("direct", "first", "centre", "unchanged")),
    ]
    stats = {
        "scope": "Post-hoc on original restarts"
        if retro
        else "Reserved wider stress on known chassis and slopes",
        "physical_trials": 0,
        "physical_result": None,
        "record": sha(GRADES[stage]),
        "start_digest": sha(PRIOR if retro else FIRST),
        "settings": digest(settings_used),
        "computed_new_starts": 0 if retro else len(first),
        "computed_new_retries": fresh,
        "historical_comparison": historical,
        "original_screen": sha(GATE),
        "prior_retries": sha(OLD) if retro else None,
        "proposal_digest": sha(RETRO if retro else FIRST),
        "settings_with_failures": len({k.rsplit("/", 1)[0] for k in runs}),
        "distinct_outcomes_in_new_retries": sum(
            len({digest(runs[k][a]) for a in controllers[k] if "omitted" not in runs[k][a]}) for k in runs
        ),
        "required_cached_screens": {
            a: 0
            if a in {"all", "unchanged", "direct"}
            else (1 if a == "stock_crossed" else len(SLOPES)) * len(FRAMES) * 33
            for a in ARMS
        },
        "first_events": dict(Counter(v["event"]["reason"] for v in first.values())),
        "totals": totals(first, runs, list(first)),
        "angle": {
            str(s): totals(first, runs, [k for k, i in settings_used.items() if i["s"] == s]) for s in SLOPES
        },
        "frame": {
            f: totals(first, runs, [k for k, i in settings_used.items() if i["frame"] == f]) for f in FRAMES
        },
        "contrasts": [contrast(runs, a, b) for a, b in contrasts],
        "same_clock_as_drawing": {
            a: sum(
                v[a].get("ms") is not None and v[a].get("ms") == v["actual_crossed"]["ms"]
                for v in runs.values()
            )
            for a in ARMS
        },
    }
    save(out / (stage + "-results.json"), stats)
    with (out / (stage + ".csv")).open("w", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(
            [
                "case",
                "arm",
                "first_held",
                "first_event",
                "first_frame",
                "retried",
                "rescued",
                "held",
                "omitted",
                "expected_ms",
                "retry_event",
                "retry_frame",
                "brake_ms",
                "charged_read",
                "crossed",
                "edge_mm",
                "lost_support_s",
                "diverged",
                "program_sha256",
            ]
        )
        for k, origin in first.items():
            for a in ARMS:
                row = runs[k][a] if k in runs else origin
                retry = k in runs and "omitted" not in row
                event = row.get("event") if retry else None
                choice = (
                    controllers[k][a]
                    if k in controllers and a in controllers[k]
                    else origin["actions"].get(a)
                )
                window = row.get("window") or {}
                w.writerow(
                    [
                        k,
                        a,
                        int(origin["held"]),
                        origin["event"]["reason"],
                        origin["event"]["frame"],
                        int(retry),
                        int(retry and row["held"]),
                        int(row["held"]),
                        row.get("omitted"),
                        choice if k in runs and type(choice) is int else "",
                        (event or {}).get("reason"),
                        (event or {}).get("frame"),
                        row.get("ms"),
                        int(a in LIVE and retry),
                        row.get("crossed"),
                        window.get("worst_edge_mm"),
                        window.get("first_support_violation_s"),
                        row.get("diverged"),
                        row.get("design_sha256"),
                    ]
                )
    print(stage, digest(stats), [(k, v["rescues"]) for k, v in stats["totals"].items()])
    print("PRIMARY", stats["contrasts"][0])
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", choices=("clock-first", *GRADES))
    p.add_argument("--shards", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/clock-report")
    p.add_argument("--stage", choices=GRADES)
    args = p.parse_args()
    if args.merge:
        require(args.shards, "supply --shards")
        merge(args.merge, args.shards)
    else:
        for stage in [args.stage] if args.stage else GRADES:
            report(stage, args.out)
