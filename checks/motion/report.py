"""Join locked actions to the two solvers *after* prediction. No controller imports this module."""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from random import Random

import numpy as np

from forge.io import ROOT, STUDY, digest, read, require, save
from forge.repair.chassis import HERE
from forge.repair.editor import EDITORS
from forge.repair.geometry import RULES
from forge.repair.policy import ARMS
from forge.repair.salvage import METHODS

GROUPS = ("ridge", "new", "parts", "wheel", "compact", "field", "recalibrated")
DRAW = 4096
SEED = "robobuilder/motion/v1/"
COUNT = (
    "starts",
    "first_pass",
    "fail",
    "proposed",
    "rejected",
    "attempt",
    "rescue",
    "rebuild",
    "failed_rebuild",
    "swap_pieces",
    "stop",
    "wasted",
    "won",
    "attempts",
    "built",
    "miss",
    "fine_n",
    "fine_change",
    "reference_requests",
    "qualified_trials",
    "reference_misses",
)


@lru_cache(maxsize=24)
def data(name):
    return read(HERE / (name + ".json"))


def programs(kind):
    if kind in ("compact", "field", "recalibrated"):
        return METHODS
    if kind == "wheel":
        return tuple(RULES)
    if kind == "parts":
        return tuple(ARMS)
    return (*ARMS, *EDITORS, "auto")


def settings(kind):
    return {"ridge": 12, "new": 48, "parts": 48, "wheel": 36, "compact": 96, "field": 72, "recalibrated": 72}[
        kind
    ]


def archive(kind):
    require(kind in GROUPS, "unknown study")
    perturbed = kind == "recalibrated"
    if perturbed:
        kind = "field"
    picks = data(kind + "-picks")
    camera = data(
        {
            "ridge": "deck",
            "new": "first",
            "parts": "first",
            "wheel": "wheel-camera",
            "compact": "compact-camera",
            "field": "field-camera",
        }[kind]
    )
    grades = None
    proofs = {}
    if kind == "ridge":
        original = read(STUDY / "agreement/oracle.json")
        trials = {name: {k: q["reason"] for k, q in row.items()} for name, row in original.items()}
        require(
            all((v["reason"] == "pass") == v["passed"] for row in original.values() for v in row.values()),
            "disagreement in old score",
        )
        fine = {}
    else:
        table = data("regular" if kind == "new" else kind + "-grade")
        require(table["picks"] == digest(picks), "grade did not use the committed choices")
        trials, fine = table["primary"], table["fine"]
    if kind in ("ridge", "new"):
        grades = data("grade-" + kind)
        require(grades["picks"] == digest(picks), "open edit choices changed")
        for group in ("ridge",) if kind == "ridge" else ("F104", "R104", "M112"):
            proofs.update(data(group + "-edits")["verdicts"])
        require(digest(proofs) == grades["gate"], "reference results changed")
    require(camera.keys() == picks["proposals"].keys(), "unpaired episodes")
    selected = picks["estimated" if perturbed else "proposals"]
    require(camera.keys() == selected.keys(), "missing camera conditions")
    return selected, camera, trials, fine, grades, proofs


def rows(kind):
    picks, camera, trials, fine, grades, proofs = archive(kind)
    first_only = data("first-failed") if kind == "ridge" else None
    contacts = data("contacts")["primary"] if kind == "parts" else None
    expected_edits = set()
    for name, record in sorted(camera.items()):
        start = record["start"]
        chassis = start.rsplit("-", 1)[0]
        key = name.rsplit("/", 1)[0] if kind in ("new", "parts") else name
        profile = "ramp" if kind == "ridge" else name.split("/")[0]
        cluster = name.split("/")[0] if kind == "ridge" else "/".join(name.split("/")[:2])
        tests = trials[key]
        require(start in tests, "missing start")
        original = tests[start]
        passed = original == "pass"
        if kind == "ridge":
            require(first_only[name] == (not passed), "wrong failure flag")
        elif kind == "parts":
            require(original == contacts[name]["parts"], "changed contact verdict")
        else:
            require(original == record["first_result"], "first verdict drift")
        for mode in programs(kind):
            proposal = choice = None
            tried = refused = hit = reference = fine_n = flip = 0
            outcome = ""
            if not passed:
                raw = picks[name]
                if mode in (*EDITORS, "auto"):
                    ms = raw["retime" if mode == "auto" else mode]
                    if ms is not None:
                        proposal = f"{start}@{ms}"
                        reference = 1
                        if proofs[proposal]["passed"]:
                            choice = proposal
                            expected_edits.add((name, choice))
                            outcome = grades["primary"][name][choice]["reason"]
                            if choice in grades["fine"].get(name, {}):
                                fine_n = 1
                                flip = int((grades["fine"][name][choice] == "pass") != (outcome == "pass"))
                        else:
                            refused = 1
                    if mode == "auto" and choice is None:
                        choice = raw["motion"]
                else:
                    choice = proposal = raw[mode]
                if choice:
                    require(choice != start, "unchanged program issued")
                    if "@" not in choice:
                        outcome = tests[choice]
                        if key in fine:
                            fine_n = 1
                            flip = int((fine[key][choice] == "pass") != (outcome == "pass"))
                    require(
                        outcome in {"pass", "stall", "timeout", "rollback", "overrun", "tip", "edge", "drop"},
                        "unscored retry",
                    )
                    tried = 1
                    hit = int(outcome == "pass")
            hardware = int(bool(choice and choice.split("@")[0].rsplit("-", 1)[0] != chassis))
            wheel_change = hardware and kind in ("wheel", "compact", "field", "recalibrated")
            qualified = not (kind in ("compact", "field", "recalibrated") and "-small-" in start)
            if kind in ("compact", "field", "recalibrated") and choice:
                require("-large-" in choice, "unqualified target")
            won = int(passed) + hit
            n = {
                "starts": 1,
                "first_pass": int(passed),
                "fail": int(not passed),
                "proposed": int(bool(proposal or choice)),
                "rejected": refused,
                "attempt": tried,
                "rescue": hit,
                "rebuild": hardware,
                "failed_rebuild": hardware * (1 - hit),
                "swap_pieces": 4 * int(wheel_change),
                "stop": int(not passed and not tried),
                "wasted": 1 + hardware - won,
                "won": won,
                "attempts": 1 + tried,
                "built": 1 + hardware,
                "miss": 1 + tried - won,
                "fine_n": fine_n,
                "fine_change": flip,
                "reference_requests": reference,
                "qualified_trials": int(qualified) + tried,
                "reference_misses": int(qualified and not passed) + tried - hit,
            }
            yield {
                "study": kind,
                "case": name,
                "profile": profile,
                "cluster": cluster,
                "frame": chassis,
                "method": mode,
                "start": start,
                "verdict": original,
                "proposal": proposal or "",
                "choice": choice or "",
                "retry": outcome,
                **n,
            }
    if grades is not None:
        require(
            expected_edits == {(k, t) for k, group in grades["primary"].items() for t in group},
            "unused or missing open-loop test",
        )


def ratio(n, d):
    return round(n / d, 6) if d else None


def metrics(t):
    s = {k: int(t[k]) for k in COUNT}
    require(
        s["first_pass"] + s["fail"] == s["starts"] and s["rescue"] + s["first_pass"] == s["won"],
        "outcome accounting",
    )
    require(
        s["wasted"] == s["built"] - s["won"] and s["fail"] == s["attempt"] + s["stop"], "attempt accounting"
    )
    ticks = 4 * s["built"] + s["attempts"]
    return {
        **s,
        "units": ticks / 5,
        "success_rate": ratio(s["won"], s["starts"]),
        "rescue_rate": ratio(s["rescue"], s["fail"]),
        "yield_per_retry": ratio(s["rescue"], s["attempt"]),
        "stress_miss_rate": ratio(s["miss"], s["attempts"]),
        "reference_miss_rate": ratio(s["reference_misses"], s["qualified_trials"]),
        "trials_per_success": ratio(s["attempts"], s["won"]),
        "cost_per_success": ratio(ticks, 5 * s["won"]),
        "retries_per_rescue": ratio(s["attempt"], s["rescue"]),
        "new_units_per_rescue": ratio(s["attempt"] + 4 * s["rebuild"], 5 * s["rescue"]),
    }


def by_method(records):
    result = defaultdict(Counter)
    for r in records:
        result[r["method"]].update({k: r[k] for k in COUNT})
    return {k: metrics(v) for k, v in result.items()}


def by_key(records, col):
    bins = defaultdict(list)
    for r in records:
        bins[r[col]].append(r)
    return {g: by_method(v) for g, v in bins.items()}


def contrast(a, b):
    # With no first or second pass a resampled cost per success is undefined.
    defined = np.isfinite(a) & np.isfinite(b)
    return interval(a[defined] - b[defined])


def interval(values):
    valid = np.sort(values[np.isfinite(values)])
    return [round(float(valid[int(len(valid) * p)]), 6) for p in (0.025, 0.975)] if len(valid) else None


def comparisons(kind):
    if kind in ("wheel", "compact", "field", "recalibrated"):
        return [("clearance", q) for q in programs(kind) if q != "clearance"]
    basic = [("motion", q) for q in ("direct", "coarse", "before", "after", "unguided")]
    return (
        basic
        if kind == "parts"
        else basic + [("retime", "fixed_time"), ("auto", "motion"), ("auto", "direct"), ("auto", "coarse")]
    )


def paired(kind, records, cohort=None):
    groups = by_key(records, "cluster")
    names = sorted(groups)
    require(len(names) == (settings(kind) // 2 if cohort else settings(kind)), "unexpected setting count")
    rng = Random(SEED + kind + (cohort or ""))
    strata = (
        [
            [
                i
                for i, k in enumerate(names)
                if (int(k.split("/")[1]) < (16 if kind == "compact" else 12)) == flag
            ]
            for flag in (True, False)
        ]
        if kind in ("compact", "field", "recalibrated")
        else [list(range(len(names)))]
    )
    ids = np.array([[rng.choice(g) for g in strata for _ in g] for _ in range(DRAW)], dtype=np.int32)
    keys = ("fail", "rescue", "wasted", "rebuild", "attempts", "won", "built", "starts")
    values = {}
    for method in programs(kind):
        a = np.array([[groups[g][method][k] for k in keys] for g in names], dtype=np.int32)
        totals = a[ids].sum(axis=1)
        cols = {k: totals[:, i] for i, k in enumerate(keys)}
        with np.errstate(invalid="ignore", divide="ignore"):
            values[method] = {
                "rescue_rate_pp": 100 * cols["rescue"] / cols["fail"],
                "wasted_per_100": 100 * cols["wasted"] / cols["starts"],
                "change_per_100": 100 * cols["rebuild"] / cols["starts"],
                "cost_per_success": (4 * cols["built"] + cols["attempts"]) / (5 * cols["won"]),
                "trials_per_success": cols["attempts"] / cols["won"],
            }
    out = {}
    for a, b in comparisons(kind):
        left = [r for r in records if r["method"] == a and r["fail"]]
        right = [r for r in records if r["method"] == b and r["fail"]]
        require([r["case"] for r in left] == [r["case"] for r in right], "unpaired contrast")
        counts = Counter((x["rescue"], y["rescue"]) for x, y in zip(left, right, strict=True))
        out[a + " vs " + b] = {
            "only_first": counts[1, 0],
            "only_second": counts[0, 1],
            "both": counts[1, 1],
            "neither": counts[0, 0],
            "intervals": {k: contrast(v, values[b][k]) for k, v in values[a].items()},
        }
    return out


def sensitivity(kind):
    if kind == "ridge":
        return None
    if kind == "recalibrated":
        kind = "field"
    grades = data("regular" if kind == "new" else kind + "-grade")
    first, second = grades["primary"], grades["fine"]
    pairs = [(first[k][q] == "pass", value == "pass") for k, r in second.items() for q, value in r.items()]
    require(
        second.keys() <= first.keys() and all(v.keys() == first[k].keys() for k, v in second.items()),
        "unequal step check",
    )
    return {
        "tests": sum(map(len, first.values())),
        "compared": len(pairs),
        "gains": pairs.count((False, True)),
        "losses": pairs.count((True, False)),
    }


def summarize(kind):
    records = list(rows(kind))
    summary = {
        "all": by_method(records),
        "chassis": by_key(records, "frame"),
        "obstacles": by_key(records, "profile"),
        "paired": paired(kind, records),
        "solver_step": sensitivity(kind),
    }
    if kind in ("compact", "field", "recalibrated"):
        summary["cohorts"] = {}
        for tag in ("small", "large"):
            table = [r for r in records if r["frame"].endswith("-" + tag)]
            summary["cohorts"][tag] = {
                "all": by_method(table),
                "paired": paired(kind, table, tag),
                "obstacles": by_key(table, "profile"),
            }
    return summary, records


def contact_report():
    c = data("contacts")
    first = data("first")
    decisions = data("new-picks")["proposals"]
    summary = {"dimensions": c["dimensions"]}
    for partition in ("primary", "fine"):
        samples = c[partition]
        a = Counter()
        for k, r in samples.items():
            a["tests"] += 1
            a["unsupported"] += int(bool(r["unsupported_ticks"]))
            a["lost"] += int(r["proxy"] == "pass" and r["parts"] != "pass")
            a["gained"] += int(r["proxy"] != "pass" and r["parts"] == "pass")
            if partition == "primary":
                require(r["proxy"] == first[k]["first_result"], "proxy did not match")
                proposal = decisions[k]["motion"]
                if proposal and r["proxy"] != "pass" and r["parts"] == "pass":
                    a["retry_on_part_pass"] += 1
                    a["rebuild_on_part_pass"] += int(
                        proposal.rsplit("-", 1)[0] != first[k]["start"].rsplit("-", 1)[0]
                    )
        summary[partition] = dict(a)
    summary["named"] = {k: {q: [v["proxy"], v["parts"]] for q, v in s.items()} for k, s in c["older"].items()}
    return summary


def run(dest, groups=GROUPS):
    dest.mkdir(parents=True, exist_ok=True)
    results = {
        "scope": "Synthetic only. All custom passes require a five-second hold. Ramp 1 is an admission check on a different task. Physical results are not scored.",
        "settings_bootstrap": DRAW,
        "contact_check": contact_report(),
        "studies": {},
    }
    with (dest / "attempts.csv").open("w", newline="") as f:
        writer = None
        for kind in groups:
            r, ledger = summarize(kind)
            results["studies"][kind] = r
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=list(ledger[0]), lineterminator="\n")
                writer.writeheader()
            writer.writerows(ledger)
            print(
                kind, [(m, s["rescue"], s["wasted"], s["attempt"]) for m, s in r["all"].items()], flush=True
            )
            for a, b in comparisons(kind)[:2]:
                print(a, b, r["paired"][a + " vs " + b]["intervals"]["rescue_rate_pp"], flush=True)
    save(dest / "scores.json", results)
    print("SCORE_DIGEST", digest(results))
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "out/repair-study")
    p.add_argument("--groups", choices=GROUPS, nargs="+", default=GROUPS)
    args = p.parse_args()
    run(args.out, args.groups)
