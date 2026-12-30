"""Pair causal stop choices with independent full and reduced results. No hardware claims."""

from __future__ import annotations

import argparse
import tempfile
from collections import Counter
from pathlib import Path
from random import Random

from checks.containment import accepted
from checks.motion.brake import CONDITIONS, FIXED, NAMED, locked
from forge.io import ROOT, digest, read, require, save
from forge.repair.chassis import HERE
from forge.repair.latch import observe


def contrast(first, second, tag):
    require(first.keys() == second.keys() and first, "unpaired trials")
    d = [int(item) - int(second[k]) for k, item in first.items()]
    r = Random("latch-v1/" + tag)
    n = len(d)
    values = sorted(100 * sum(r.choice(d) for _ in d) / n for _ in range(4096))
    return {
        "matched": n,
        "only_event": d.count(1),
        "only_timer": d.count(-1),
        "gain_pp": round(100 * sum(d) / n, 3),
        "interval_pp": [round(values[i], 3) for i in (102, 3993)],
    }


def check(population, picks, eligible):
    source = read(HERE / ("brake-" + population + ".json"))
    require(
        source["choices"] == digest(picks) and picks[population].keys() == source["rows"].keys(),
        "wrong brake lock",
    )
    trials = source["rows"]
    prior = set(CONDITIONS if population == "full" else NAMED)
    count = Counter()
    obs = {}
    for name, table in sorted(trials.items()):
        trigger = picks[population][name]
        ms = trigger["brake_ms"]
        expected = {str(t) for t in FIXED}
        if ms in eligible:
            expected.add(str(ms))
        require(table.keys() == expected, "missing timer result")
        active = table.get(str(ms), {})
        matched = active.get("prefix_match") is True
        count["compared"] += int(bool(active))
        count["prefix_matched"] += int(matched)
        row = {
            "event": bool(matched and active.get("held")),
            **{str(t): table[str(t)]["held"] for t in FIXED},
        }
        for x in table.values():
            if population == "full":
                require(x["held"] == accepted(x), "different stop metric")
                if x.get("incomplete"):
                    require(not x["held"], "truncated simulation received credit")
                    count["incomplete"] += 1
            else:
                require(x["held"] == (x["reason"] == "pass"), "different reduced score")
                if "fine" in x:
                    count["half_step"] += 1
                    count["flips"] += int(x["held"] != (x["fine"] == "pass"))
        obs[name] = row
        if name not in prior:
            count["settings"] += 1
            count[trigger["reason"]] += 1
            count["camera_samples"] += len(trigger["prefix"])
            if ms not in eligible:
                count["rejected"] += 1
            if trigger["reason"] == "timeout":
                count["timeout_passes"] += int(row["event"])
    cohort = {n: t for n, t in obs.items() if n not in prior}
    require(len(cohort) == (12 if population == "full" else 48), "incomplete new cohort")
    outcomes = {key: sum(int(t[key]) for t in cohort.values()) for key in ["event", *map(str, FIXED)]}
    d2 = {n: t for n, t in cohort.items() if not t["3050"]}
    sensors = {
        m: {
            "won": w,
            "miss": len(cohort) - w,
            "trials_per_success": round(len(cohort) / w, 5) if w else None,
            "rescues_of_3050": sum(t[m] for t in d2.values()),
        }
        for m, w in outcomes.items()
    }
    return {
        "counts": dict(count),
        "fresh": sensors,
        "original_failures": len(d2),
        "diagnostic": {n: obs[n] for n in sorted(prior)},
        "contrasts": {
            str(k): contrast(
                {n: v["event"] for n, v in cohort.items()},
                {n: v[str(k)] for n, v in cohort.items()},
                population + "/" + str(k),
            )
            for k in FIXED
        },
    }


def result(folder):
    picks, files = locked(folder)
    report = {p: check(p, picks, set(files)) for p in ("full", "reduced")}
    # Every reachable slot, including the timeout, must have an exact stock reference pass.
    slots = set()
    for frame in range(6, 33):
        stream = [round(-21 + 115 * i / frame) for i in range(frame + 1)]
        ms = observe(iter(stream))["brake_ms"]
        require(ms in files, "unsupported brake branch")
        slots.add(ms)
    return {
        "scope": "Simulated event-driven retry with additional camera samples. No device or physical test.",
        "time_bins_ms": sorted(slots),
        "qualification_count": len(files),
        "solvers": report,
    }


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--out", type=Path, default=ROOT / "out/repair-study/braking.json")
    options = args.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        r = result(Path(tmp))
        save(options.out, r)
        print("BRAKE_DIGEST", digest(r))
        for pop, b in r["solvers"].items():
            print(pop, b["counts"], {k: v["won"] for k, v in b["fresh"].items()}, b["contrasts"]["3050"])
