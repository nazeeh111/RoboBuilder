"""Recompute ramp menus, observations, support scores and paired comparisons from numeric records."""

from __future__ import annotations

import argparse
import csv
import math
import tempfile
from collections import Counter
from pathlib import Path
from random import Random

from checks.containment import accepted
from checks.motion.slope_gate import (
    CHALLENGES,
    FRAMES,
    GATE,
    INITIAL,
    SLOPES,
    STOCK,
    TIMES,
    dimensions,
    draft,
    slots,
)
from checks.motion.slope_test import ARMS, FIRST, RETRY, RULES, library, lock, plan
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.repair.chassis import HERE
from forge.repair.landmark import decide


def identities():
    with tempfile.TemporaryDirectory() as tmp:
        return {
            (frame, t): sha(draft(frame, t, Path(tmp) / frame / str(t))[1])
            for frame in FRAMES
            for t in (*TIMES, 4050)
        }


def verify_stop(r, ms):
    """A crossing alone is insufficient, even with ample margin at the final snapshot."""
    require(all(type(r[k]) is bool for k in ("held", "complete", "crossed")), "bad verdict")
    complete, w, goal = r["complete"], r["window"], r["goal_s"]
    brakes = r["brakes"]
    require(set(brakes) <= {"motor_f", "motor_r"}, "unknown drive")
    require(all(t >= (ms or 4050) / 1000 - 0.0001 for t in brakes.values()), "brake fired early")
    if goal is not None:
        require(math.isfinite(goal) and 0 <= goal <= 10.001, "bad goal clock")
    if w:
        require(
            complete
            and goal is not None
            and goal <= 5.001
            and -0.0001 <= w["start_s"] - goal < 0.0106
            and w["samples"] == 501
            and abs(w["end_s"] - w["start_s"] - 5) < 0.001
            and len(w["edge_10hz_mm"]) == 51
            and w["worst_edge_mm"] <= min(w["edge_10hz_mm"]) + 0.0051,
            "incomplete stop record",
        )
        require(
            w["brakes_in_time"] == (len(brakes) == 2 and max(brakes.values()) <= goal + 4),
            "incorrect brake verdict",
        )
        require(
            w["worst_edge_mm"] <= w["final_edge_mm"]
            and w["worst_height_mm"] <= w["last_min_height_mm"] <= w["last_max_height_mm"],
            "inconsistent support extrema",
        )
        for key in ("first_support_violation_s", "first_front_overrun_s"):
            require(
                w[key] is None or w["start_s"] - 0.001 <= w[key] <= w["end_s"] + 0.001,
                "support violation outside measurement",
            )
    elif complete:
        require(goal is None or goal > 4.989, "missing support window")
    require(r["held"] == bool(ms and complete and accepted(r)), "incorrect hold credit")


def same_panel(s, drawing):
    """Verify every recorded dimension. A bisection can end on either side of the last bit."""
    from robobuilder.core.obstacles import BRICK_PLATE, BRICK_STUD, final_ramp_geometry

    local = dimensions(s)
    if local == drawing:
        return True
    # Solve h/tan(a) + p*tan(a) = k*stud for the small root without
    # subtractive cancellation. At 24.5 degrees the Linux value agrees
    # exactly with this solution, two ULP below the arm64 Mac bisection.
    raw = final_ramp_geometry(s / 10)
    h, length = raw["seat_m"], raw["stop_to_seat_studs"] * BRICK_STUD
    a = math.atan(2 * h / (length + math.sqrt(length**2 - 4 * BRICK_PLATE * h)))
    check = digest({**raw, "slope_rad": a})
    return abs(raw["slope_rad"] - a) <= 2 * math.ulp(a) and drawing == {**local, "geometry": check}


def verify_gate(gate, ids=None):
    ids = ids or identities()
    params = sha(ROOT / "robobuilder/sim/params/learned.json")
    require(set(gate) == set(map(str, (*SLOPES, STOCK))), "wrong ramp coverage")
    old = read(HERE / "window-gate.json")["G104"]
    changed = []
    for s, page in gate.items():
        require(
            same_panel(int(s), page["drawing"]) and page["parameters"] == params,
            "wrong drawing or dynamics",
        )
        require(page["frames"].keys() == FRAMES.keys(), "wrong frame coverage")
        for frame, entries in page["frames"].items():
            require(set(entries) == set(map(str, TIMES)), "wrong timer coverage")
            for t, e in entries.items():
                require(
                    e["sha256"] == ids[frame, int(t)] and e["runs"].keys() == CHALLENGES.keys(),
                    "wrong timer, hardware or perturbation coverage",
                )
                for r in e["runs"].values():
                    verify_stop(r, int(t))
                if s == str(STOCK) and frame == "G104":
                    require(
                        e["sha256"] == old[t]["sha256"] and old[t]["params_sha256"] == params,
                        "original program changed",
                    )
                    if (int(t) in slots(entries, "crossed")) != old[t]["passed"]:
                        changed.append(int(t))
    return sorted(changed)


def exclusions(gate):
    return [k for k in FRAMES if INITIAL not in slots(gate[str(STOCK)]["frames"][k], "crossed")]


def check_observation(row, item, choice, ids):
    if not choice:
        why = "empty menu" if choice == [] else "invalid first measurement"
        require(row == {"omitted": why, "held": False}, "wrong omitted action")
        return
    x = row["x"]
    e = decide(item["span_mm"], item["crest_mm"], x)
    require(e == row["event"] and e["frame"] + 1 == len(x), "different decision or future frames")
    if e["reason"] != "incomplete":
        require(abs(row["at_s"] - 0.125 * e["frame"]) < 0.001, "wrong sample time")
    else:
        require(row["at_s"] is None, "missing observation given a time")
    # Independent implementation. The landmark reader's default brake belongs
    # to an older study. Here only the frame and validity determine the clock.
    ms = choice
    if isinstance(choice, list):
        ms = (
            next((t for t in sorted(choice) if t >= (e["frame"] + 1) * 125), None)
            if e["reason"] == "crossing"
            else None
        )
        if ms:
            require(ms / 1000 - row["at_s"] >= 0.124, "insufficient latency")
    require(
        row["ms"] == ms and row["design_sha256"] == ids[item["frame"], ms or 4050],
        "unexpected command or design",
    )
    require(not (row["diverged"] and row["complete"]), "divergence reported complete")
    verify_stop(row, ms)


def audit(first, retry=None):
    g, ids = read(GATE), identities()
    verify_gate(g, ids)
    ex = exclusions(g)
    expected = lock()
    settings = {k: i for k, i in plan().items() if i["frame"] not in ex}
    require(
        first["lock"] == expected and first["excluded"] == ex and first["runs"].keys() == settings.keys(),
        "missing starts or different precommitted study",
    )
    for k, i in settings.items():
        r = first["runs"][k]
        check_observation(r, i, INITIAL, ids)
        e = r["event"]
        direct = None
        if e["reason"] in ("crossing", "timeout"):
            direct = 2750 if e["reason"] == "crossing" and e["frame"] * 125 <= INITIAL else 3350
        require(
            r["actions"] == {"unchanged": INITIAL, "direct": direct, **library(g, i["frame"], i["s"])},
            "different deposited action",
        )
    failed = {k for k, r in first["runs"].items() if not r["held"]}
    if retry is None:
        return failed
    require(
        retry["lock"] == expected
        and retry["excluded"] == ex
        and retry["first_sha256"] == sha(FIRST)
        and set(retry["runs"]) == failed,
        "unmatched restarts or changed first evidence",
    )
    for k, group in retry["runs"].items():
        require(group.keys() == set(ARMS), "missing comparator")
        cache = {}
        rows = []
        for arm, r in group.items():
            choice = first["runs"][k]["actions"][arm]
            check_observation(r, settings[k], choice, ids)
            require(cache.setdefault(digest(choice), r) == r, "identical policy mismatch")
            if "omitted" not in r:
                rows.append(r)
        # No policy has yet changed the program at any observed frame in this interval.
        n = min(min(len(r["x"]), math.ceil((r["ms"] or 4050) / 125)) for r in rows)
        require(len({tuple(r["x"][:n]) for r in rows}) == 1, "different pre-brake pixels")
    return failed


def merge(stage, folder):
    if stage == "gate":
        result = {str(s): read(folder / f"slope-gate-{s}.json") for s in (*SLOPES, STOCK)}
        dest = GATE
        print("G104 reference disagreements", verify_gate(result), "excluded frames", exclusions(result))
        for s, v in result.items():
            for name, frame in v["frames"].items():
                print(s, v["drawing"]["actual"], name, slots(frame, "crossed"), slots(frame, "held"))
    else:
        dest = FIRST if stage == "first" else RETRY
        result = None
        for s in SLOPES:
            page = read(folder / f"slope-{stage}-{s}.json")
            rows = page.pop("runs")
            if result is None:
                result = {**page, "runs": {}}
            require(
                page == {k: v for k, v in result.items() if k != "runs"}
                and all(k.split("/")[0] == str(s) for k in rows),
                "wrong shard",
            )
            result["runs"].update(rows)
        failed = audit(result) if stage == "first" else audit(read(FIRST), result)
        print("Failed starts", len(failed))
    require(
        not dest.is_symlink() and (not dest.exists() or read(dest) == result), "attempt to replace a deposit"
    )
    if not dest.exists():
        with dest.open("xb") as f:
            f.write(encode(result) + b"\n")
    print("VERIFIED", dest.name, sha(dest))


def divide(a, b):
    return round(a / b, 6) if b else None


def totals(initial, retry, keys):
    start = [initial[k] for k in keys]
    n = len(start)
    failures = [k for k in keys if k in retry]
    result = {}
    for arm in ARMS:
        attempted = [k for k in failures if "omitted" not in retry[k][arm]]
        retried = [retry[k][arm] for k in attempted]
        rows = start + retried
        solves = sum(r["held"] for r in rows)
        rescues = sum(r["held"] for r in retried)
        crossings = sum(r["crossed"] for r in rows)
        require(solves == n - len(failures) + rescues and solves <= crossings, "bad count")
        reads = len(retried) if arm in RULES else 0
        raw = 8 * n + 2 * len(rows)
        entry = {
            "starts": n,
            "first_holds": n - len(failures),
            "first_failures": len(failures),
            "retried": len(retried),
            "omitted": len(failures) - len(retried),
            "omissions": dict(Counter(retry[k][arm]["omitted"] for k in failures if k not in attempted)),
            "extra_reads": reads,
            "without_slot": sum(r["ms"] is None for r in retried),
            "rescued": rescues,
            "rescue_rate": divide(rescues, len(failures)),
            "held": solves,
            "holds_per_start": divide(solves, n),
            "attempts": len(rows),
            "attempts_per_success": divide(len(rows), solves),
            "proxy_cost": raw / 10,
            "cost_per_success": divide(raw, 10 * solves),
            "proxy_with_reads": (raw + reads) / 10,
            "cost_per_success_with_reads": divide(raw + reads, 10 * solves),
            "new_builds": 0,
            "unsuccessful_builds": n - solves,
            "crossed": crossings,
            "crossed_without_credited_hold": crossings - solves,
            "crossed_without_support": sum(r["crossed"] and not accepted(r) for r in rows),
            "support_lost": sum(
                r["crossed"] and (r["window"] or {}).get("first_support_violation_s") is not None
                for r in rows
            ),
            "missing_window_after_goal": sum(r["goal_s"] is not None and not r["window"] for r in rows),
            "incomplete": sum(not r["complete"] for r in rows),
            "diverged": sum(r["diverged"] for r in rows),
            "events": dict(Counter(r["event"]["reason"] for r in retried)),
            "brakes_ms": dict(Counter(str(r["ms"]) for r in retried if r["ms"] is not None)),
            "wins_disallowed_by": {
                policy: sum(
                    retry[k][arm]["held"] and retry[k][arm]["ms"] not in initial[k]["actions"][policy]
                    for k in attempted
                )
                for policy in RULES
            },
        }
        result[arm] = entry
    return result


def contrast(retry, left, right, layouts=tuple(FRAMES)):
    diffs = {
        k: int(group[left]["held"]) - int(group[right]["held"])
        for k, group in retry.items()
        if k.rsplit("/", 1)[1] in layouts
    }
    # Keep paired layouts together, including draws with no initial failures.
    blocks = []
    for s in SLOPES:
        angle = []
        for i in range(8):
            vals = [diffs[k] for f in layouts if (k := f"{s}/{i:02d}/{f}") in diffs]
            angle.append((sum(vals), len(vals)))
        blocks.append(angle)
    gen = Random("screen-v1/paired")
    draws = []
    for _ in range(4096):
        num, den = map(sum, zip(*(gen.choice(group) for group in blocks for _ in group), strict=True))
        if den:
            draws.append(100 * num / den)
    draws.sort()
    return {
        "a": left,
        "b": right,
        "layouts": list(layouts),
        "failures": len(diffs),
        "only_a": [k for k, v in diffs.items() if v == 1],
        "only_b": [k for k, v in diffs.items() if v == -1],
        "difference_pp": divide(100 * sum(diffs.values()), len(diffs)),
        "paired_interval_pp": [round(draws[int(q * len(draws))], 3) for q in (0.025, 0.975)]
        if draws
        else None,
        "valid_draws": len(draws),
    }


def run(out):
    first, retry = read(FIRST), read(RETRY)
    failed = audit(first, retry)
    bank = read(GATE)
    initial = first["runs"]
    rows = retry["runs"]
    settings = {k: i for k, i in plan().items() if k in initial}
    screening = [
        r
        for page in bank.values()
        for frame in page["frames"].values()
        for slot in frame.values()
        for r in slot["runs"].values()
    ]
    actual_retries = sum(len({digest(v) for v in initial[k]["actions"].values() if v}) for k in failed)
    comparisons = [
        ("actual_crossed", "stock_crossed"),
        ("actual_held", "stock_held"),
        ("actual_held", "actual_crossed"),
        ("stock_held", "stock_crossed"),
        *((a, b) for a in ("actual_crossed", "actual_held") for b in ("direct", "unchanged")),
    ]
    report = {
        "scope": "Full dynamics and synthetic RGB only. No hardware, physical films or new labels.",
        "physical_trials": 0,
        "physical_success": None,
        "first_sha256": sha(FIRST),
        "retry_sha256": sha(RETRY),
        "gate_sha256": sha(GATE),
        "excluded": first["excluded"],
        "settings": 8 * len(SLOPES),
        "first_events": dict(Counter(r["event"]["reason"] for r in initial.values())),
        "resources": {
            "screen_trials_per_frame_per_drawing": len(TIMES) * len(CHALLENGES),
            "stock_unique": len(FRAMES) * len(TIMES) * len(CHALLENGES),
            "measured_unique": len(SLOPES) * len(FRAMES) * len(TIMES) * len(CHALLENGES),
            "gate_runs": len(screening),
            "incomplete": sum(not r["complete"] for r in screening),
            "gate_crossings": sum(r["crossed"] for r in screening),
            "gate_holds": sum(r["held"] for r in screening),
            "G104_reference_changes_ms": verify_gate(bank),
            "distinct_first": len(initial),
            "distinct_retries": actual_retries,
            "unique_trajectories": len(screening) + len(initial) + actual_retries,
        },
        "drawing": {
            s: {
                **v["drawing"],
                "menus": {
                    f: {t: slots(page, t) for t in ("crossed", "held")} for f, page in v["frames"].items()
                },
            }
            for s, v in bank.items()
        },
        "totals": totals(initial, rows, list(initial)),
        "by_angle": {
            str(s): totals(initial, rows, [k for k, i in settings.items() if i["s"] == s]) for s in SLOPES
        },
        "by_frame": {
            f: totals(initial, rows, [k for k, i in settings.items() if i["frame"] == f]) for f in FRAMES
        },
        "comparisons": [contrast(rows, *pair) for pair in comparisons],
        "frame_contrasts": [contrast(rows, *comparisons[0], (frame,)) for frame in FRAMES],
    }
    save(out / "slope.json", report)
    with (out / "slope.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "case",
                "nominal_deg",
                "actual_deg",
                "frame",
                "setting",
                "reversed",
                "crest_mm",
                "target_mm",
                "arm",
                "first_event",
                "first_frame",
                "first_held",
                "retry",
                "omitted",
                "rescued",
                "held",
                "retry_observation",
                "event",
                "event_frame",
                "program_ms",
                "sha256",
                "complete",
                "crossed",
                "first_loss_s",
                "min_edge_mm",
                "stock_crossed",
                "actual_crossed",
                "stock_held",
                "actual_held",
            ]
        )
        for k, i in settings.items():
            first_row = initial[k]
            for arm in ARMS:
                r = rows[k][arm] if k in failed else first_row
                attempted = k in failed and "omitted" not in r
                win = r.get("window") or {}
                e = r.get("event") or {}
                w.writerow(
                    [
                        k,
                        i["angle"],
                        i["actual"],
                        i["frame"],
                        i["index"],
                        int(i["mirrored"]),
                        i["crest_mm"],
                        i["line_mm"],
                        arm,
                        first_row["event"]["reason"],
                        first_row["event"]["frame"],
                        int(first_row["held"]),
                        int(attempted),
                        r.get("omitted", ""),
                        int(attempted and r["held"]),
                        int(r["held"]),
                        int(attempted and arm in RULES),
                        e.get("reason"),
                        e.get("frame"),
                        r.get("ms"),
                        r.get("design_sha256"),
                        r.get("complete"),
                        r.get("crossed"),
                        win.get("first_support_violation_s"),
                        win.get("worst_edge_mm"),
                        *(int(r["ms"] in first_row["actions"][a]) if r.get("ms") else "" for a in RULES),
                    ]
                )
    print("SLOPE", digest(report), report["resources"])
    print([(name, r["rescued"], r["retried"], r["held"]) for name, r in report["totals"].items()])
    print("PRIMARY", report["comparisons"][0])
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", choices=("gate", "first", "retry"))
    p.add_argument("--shards", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/slope-report")
    a = p.parse_args()
    if a.merge:
        require(a.shards, "provide --shards")
        merge(a.merge, a.shards)
    else:
        run(a.out)


if __name__ == "__main__":
    main()
