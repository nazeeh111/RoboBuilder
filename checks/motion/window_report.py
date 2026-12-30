"""Validate the reserve, raw RGB decisions, counterfactual identities and measurement cost."""

from __future__ import annotations

import argparse
import csv
import tempfile
from collections import Counter
from pathlib import Path
from random import Random

from checks.motion.landmark_report import ratio, validate
from checks.motion.window_fit import fit
from checks.motion.window_gate import FRAMES, TABLE, TIMES, approved, draft
from checks.motion.window_test import (
    ANGLES,
    ARMS,
    FIRST,
    MODEL,
    RETRY,
    choices,
    lock,
    plan,
)
from forge.io import ROOT, digest, read, require, save, sha
from forge.judge import check_binding
from forge.repair.landmark import decide
from forge.repair.span import ALLOWED, INITIAL
from forge.repair.window import USUAL, live_time


def reference():
    g = read(TABLE)
    require(set(g) == set(FRAMES), "different frames")
    with tempfile.TemporaryDirectory() as tmp:
        for frame, rows in g.items():
            require(set(rows) == set(map(str, TIMES)), "incomplete time check")
            for t, v in rows.items():
                _, p = draft(frame, int(t), Path(tmp) / frame / t)
                check_binding(v, p, "ramp", 1)
                require(
                    sha(ROOT / "robobuilder/sim/params/learned.json") == v["params_sha256"]
                    and v["validate"]["ok"]
                    and not v["review_critical"]
                    and len(v["nudges"]) == 2
                    and not any(w.get("error") for w in (v["plain"], *v["nudges"])),
                    "incomplete qualification",
                )
    return g


def check_row(row, item, action, gate):
    if action in ("live", "prior_live"):
        slots = USUAL if action == "prior_live" else approved(gate, item["frame"])
        event = decide(item["span_mm"], item["crest_mm"], row["x"])
        clock = live_time(event, slots)
        require(row["fixed_ms"] is None and clock == row["ms"], "different clock branch")
        if clock:
            require(clock / 1000 - row["at_s"] >= 0.124, "no time to act")
        # The sensor's original event has a 2.85 s minimum. Compare its trace
        # and timestamp directly. Only the downstream clock compiler can differ.
        if event["reason"] == "crossing":
            validate({**row, "fixed_ms": clock}, item, clock, gate[item["frame"]])
            return
        action = "trigger"
    validate(row, item, action, gate[item["frame"]])


def audit(first, retry=None):
    gate = reference()
    model = fit()
    require(model == read(MODEL), "fit drift")
    excluded = [k for k in FRAMES if not all(gate[k][str(t)]["passed"] for t in ALLOWED)]
    settings = {k: r for k, r in plan().items() if r["frame"] not in excluded}
    require(
        first["lock"] == lock()
        and first["excluded"] == excluded
        and settings
        and settings.keys() == first["runs"].keys(),
        "incomplete or changed bank",
    )
    for name, item in settings.items():
        r = first["runs"][name]
        check_row(r, item, INITIAL, gate)
        picks = choices(
            r["x"],
            item["span_mm"],
            item["crest_mm"],
            model["selected"]["cutoff"],
            approved(gate, item["frame"]),
        )
        require(r["actions"] == picks, "invalid proposed action")
    failed = {k for k, v in first["runs"].items() if not v["held"]}
    if retry is None:
        return failed
    require(
        retry["first_sha256"] == sha(FIRST)
        and retry["lock"] == first["lock"]
        and retry["excluded"] == excluded
        and retry["runs"].keys() == failed,
        "incomplete or changed restarts",
    )
    for key, rows in retry["runs"].items():
        actions = first["runs"][key]["actions"]
        require(
            set(rows) == set(ARMS)
            and rows["selective"] == actions["selective"]
            and rows["selective"] in ("first_film", "live"),
            "selection after scoring",
        )
        for arm in ARMS[:-1]:
            check_row(rows[arm], settings[key], actions[arm], gate)
        runs = [rows[a] for a in ARMS[:-1] if "skipped" not in rows[a]]
        n = min(min(len(r["x"]) for r in runs), min(((r["ms"] or 4050) + 124) // 125 for r in runs))
        require(len({tuple(r["x"][:n]) for r in runs}) == 1, "different pre-brake evidence")
        same = {}
        for r in runs:
            if r["ms"] is None:
                continue
            snapshot = {
                k: r[k]
                for k in ("design_sha256", "brakes", "x", "goal_s", "window", "diverged", "crossed", "end_s")
            }
            require(same.setdefault(r["ms"], snapshot) == snapshot, "same bytes had different trajectories")
    return failed


def merge(stage, home):
    dest = FIRST if stage == "first" else RETRY
    obj = None
    for angle in ANGLES:
        v = read(home / f"window-{stage}-{angle}.json")
        trials = v.pop("runs")
        require(all(k.startswith(str(angle) + "/") for k in trials), "unknown case")
        if obj is None:
            obj = {**v, "runs": {}}
        require(v == {k: d for k, d in obj.items() if k != "runs"}, "different simulation shard")
        obj["runs"].update(trials)
    failed = audit(obj) if stage == "first" else audit(read(FIRST), obj)
    require(not dest.exists() or read(dest) == obj, "would replace a frozen result")
    if not dest.exists():
        save(dest, obj)
    print("MERGED", dest.name, len(obj["runs"]), len(failed), "failed starts", sha(dest))


def rowset(first, retry):
    settings = plan()
    for name, start in first.items():
        p = settings[name]
        for arm in ARMS:
            selected = start["actions"]["selective"] if arm == "selective" else arm
            follow = retry[name][selected] if name in retry else None
            tried = bool(follow and "skipped" not in follow)
            rows = [start, follow] if tried else [start]
            last = rows[-1]
            won = any(r["held"] for r in rows)
            measure = tried and selected in ("live", "prior_live")
            yield {
                "case": name,
                "nominal_degrees": p["angle"],
                "setting": p["index"],
                "frame": p["frame"],
                "arm": arm,
                "first_hold": int(start["held"]),
                "first_cue": start["event"]["reason"],
                "choice": selected if name in retry else "stop after success",
                "tries": len(rows),
                "measured": int(measure),
                "retry_trigger": last["event"]["reason"] if measure else "",
                "brake_ms": last["ms"] if tried else "",
                "rescue": int(tried and last["held"]),
                "held": int(won),
                "crossed": sum(r["crossed"] for r in rows),
                "only_crossed": sum(r["crossed"] and not r["held"] for r in rows),
                "unqualified": sum(not r["qualified"] for r in rows),
                "miss": sum(r["qualified"] and not r["held"] for r in rows),
                "diverged": sum(r["diverged"] for r in rows),
                "no_brakes": sum(len(r["brakes"]) != 2 for r in rows),
                "decisive_frames": len(start["x"]) + (len(last["x"]) if measure else 0),
                "recorded_frames": sum(len(r["x"]) for r in rows),
                "first_loss_s": (last.get("window") or {}).get("first_support_violation_s"),
                "design_sha256": last.get("design_sha256"),
            }


def stats(rows):
    result = {}
    for a in ARMS:
        group = [r for r in rows if r["arm"] == a]
        c = Counter()
        for row in group:
            c.update({k: v for k, v in row.items() if type(v) is int})
        n = len(group)
        fails = n - c["first_hold"]
        solved = c["held"]
        cost = 8 * n + 2 * c["tries"]
        require(
            solved == c["first_hold"] + c["rescue"] == c["crossed"] - c["only_crossed"], "unexpected credit"
        )
        result[a] = {
            "starts": n,
            "first_failures": fails,
            "rescues": c["rescue"],
            "rescue_rate": ratio(c["rescue"], fails),
            "tried_again": c["tries"] - n,
            "held": solved,
            "unsuccessful_assemblies": n - solved,
            "new_assemblies": 0,
            "trials": c["tries"],
            "trials_per_success": ratio(c["tries"], solved),
            "observed_retries": c["measured"],
            "camera_samples": c["recorded_frames"],
            "decision_samples": c["decisive_frames"],
            "crossings": c["crossed"],
            "crossings_without_hold": c["only_crossed"],
            "unqualified": c["unqualified"],
            "reference_misses": c["miss"],
            "diverged": c["diverged"],
            "missing_brakes": c["no_brakes"],
            "cost": cost / 10,
            "camera_inclusive_cost": (cost + c["measured"]) / 10,
            "cost_per_success": ratio(cost, 10 * solved),
            "camera_inclusive_per_success": ratio(cost + c["measured"], 10 * solved),
        }
    return result


def paired(rows, method, reference):
    sides = [{r["case"]: r for r in rows if r["arm"] == arm} for arm in (method, reference)]
    a, b = sides
    require(a.keys() == b.keys(), "unpaired study")
    groups = {angle: [[] for _ in range(8)] for angle in ANGLES}
    diff = Counter()
    for k, t in a.items():
        d = t["held"] - b[k]["held"]
        diff[d] += 1
        groups[t["nominal_degrees"]][t["setting"]].append(
            (d, 1 - t["first_hold"], t["measured"] - b[k]["measured"])
        )
    blocks = [
        [(sum(d[0] for d in block), sum(d[1] for d in block), sum(d[2] for d in block)) for block in g]
        for g in groups.values()
    ]
    rng = Random("window-v1/bootstrap")
    sample = []
    for _ in range(4096):
        batch = [rng.choice(g) for g in blocks for _ in g]
        num, den, measures = map(sum, zip(*batch, strict=True))
        if den:
            sample.append((100 * num / den, 100 * measures / den))

    def interval(i):
        seq = sorted(x[i] for x in sample)
        return [round(seq[int(q * len(seq))], 3) for q in (0.025, 0.975)] if seq else None

    return {
        "a": method,
        "b": reference,
        "a_only": diff[1],
        "b_only": diff[-1],
        "gain_pp": ratio(100 * (diff[1] - diff[-1]), sum(1 - x["first_hold"] for x in a.values())),
        "interval_pp": interval(0),
        "measurement_delta_pp_interval": interval(1),
        "valid_draws": len(sample),
    }


def run(out):
    a, b = read(FIRST), read(RETRY)
    failed = audit(a, b)
    rows = list(rowset(a["runs"], b["runs"]))
    report = {
        "scope": "Simulated restarts with paired latent settings, no device control",
        "physical_trials": 0,
        "physical_success": None,
        "first_failures": len(failed),
        "excluded": a["excluded"],
        "selected_cutoff": read(MODEL)["selected"]["cutoff"],
        "all": stats(rows),
        "frame": {f: stats([r for r in rows if r["frame"] == f]) for f in FRAMES if f not in a["excluded"]},
        "slope": {str(angle): stats([r for r in rows if r["nominal_degrees"] == angle]) for angle in ANGLES},
        "pairs": [
            paired(rows, x, y)
            for x, y in [
                ("live", "prior_live"),
                ("selective", "live"),
                ("selective", "first_film"),
                ("selective", "unchanged"),
            ]
        ],
    }
    save(out / "window.json", report)
    with (out / "window.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print("WINDOW", digest(report), report["pairs"][:2])
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", choices=("first", "retry"))
    p.add_argument("--shards", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/window-results")
    args = p.parse_args()
    if args.merge:
        require(args.shards is not None, "provide all six shards")
        merge(args.merge, args.shards)
    else:
        run(args.out)
