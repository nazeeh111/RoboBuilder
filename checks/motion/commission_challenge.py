"""Post-selection challenge on new settings. Imported by the evaluation command only."""

from __future__ import annotations

import argparse
import csv
import tempfile
from pathlib import Path
from random import Random

from checks.motion.beam_record import deposit
from checks.motion.commission_bank import CHOICES, validate
from checks.motion.commission_screen import FOLDER, choices, replay
from checks.motion.preload_gate import GATE, verify
from forge.io import ROOT, digest, encode, read, require, save, sha
from forge.repair.chassis import HERE
from forge.repair.commission import ANGLES, FRAMES, PROGRAMS

DATA = HERE / "commission-challenge.json"


def audit(data, folder=FOLDER):
    require(data.keys() == set(map(str, ANGLES)), "incomplete challenge set")
    ids = verify(read(GATE), full=False)
    result = {}
    for angle in ANGLES:
        path = folder / f"challenge-{angle}.json"
        entry = data[str(angle)]
        require(sha(path) == entry["sha256"], "different challenge evidence")
        # The frozen draw generator returns tuples. JSON represents them as arrays.
        # Require the exact same serialized values before restoring container types.
        stored = entry["data"]
        conditions = list(map(tuple, stored["conditions"]))
        restored = {**stored, "conditions": conditions}
        require(encode(restored) == encode(stored), "changed simulation input")
        result[str(angle)] = validate(angle, FRAMES, True, restored, read(path), ids)
    return result


def merge(shards):
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        data = {}
        for n in ANGLES:
            name = f"challenge-{n}.json"
            p = shards / ("record-" + name)
            deposit(home / name, p.read_bytes())
            data[str(n)] = {"data": read(shards / ("commission-" + name)), "sha256": sha(p)}
        audit(data, home)
        for p in home.iterdir():
            deposit(FOLDER / p.name, p.read_bytes())
    deposit(DATA, encode(data) + b"\n")


def paired(values, left, right):
    rng = Random("commission-v1/contrast")
    changes = []
    for rows in values.values():
        changes.append([int(v[left]["strict"]) - int(v[right]["strict"]) for v in rows])
    if not changes:
        return None
    gains = sum(x == 1 for group in changes for x in group)
    losses = sum(x == -1 for group in changes for x in group)
    n = sum(map(len, changes))
    samples = sorted(
        100 * sum(rng.choice(group) for group in changes for _ in group) / n for _ in range(4096)
    )
    return {
        "settings": n,
        "left": left,
        "right": right,
        "strict_gains": gains,
        "strict_losses": losses,
        "difference_pp": round(100 * (gains - losses) / n, 4),
        "paired_interval_pp": [round(samples[int(x * 4096)], 4) for x in (0.025, 0.975)],
    }


def totals(rows):
    count = len(rows)
    solves = sum(r["strict"] for r in rows)
    return {
        "tests": count,
        "strict": solves,
        "held": sum(r["held"] for r in rows),
        "crossed": sum(r["crossed"] for r in rows),
        "solver_failures": sum(r["reason"] == "solver failure" for r in rows),
        "crossed_without_hold": sum(r["crossed"] and not r["held"] for r in rows),
        "tests_per_strict": round(count / solves, 5) if solves else None,
    }


def report(out):
    # Choose only from design observations. Never pass a challenge row to the selector.
    screen = replay()
    frozen = choices(screen)
    require(frozen == read(CHOICES), "choice changed after commitment")
    challenges = audit(read(DATA))
    records = []
    matches = {}
    policies = {}
    for n, group in challenges.items():
        chosen = frozen["choices"][n]["selected"]
        registry = policies[n] = {"selected": chosen, "action": frozen["choices"][n]["action"], "checks": {}}
        if chosen:
            frame, policy = chosen.split("/")
            rows = [
                {**{a: group[frame][a][j] for a in PROGRAMS}, "selected": group[frame][policy][j]}
                for j in range(6)
            ]
            matches[n] = rows
            registry["outcomes"] = totals([r["selected"] for r in rows])
        for name in FRAMES:
            for p in PROGRAMS:
                plan = name + "/" + p
                grades = group[name][p]
                passed = all(r["strict"] for r in screen[n][name][p])
                registry["checks"][plan] = {"screen": passed, **totals(grades)}
                for j, r in enumerate(grades):
                    records.append(
                        [
                            n,
                            j,
                            name,
                            p,
                            int(passed),
                            int(plan == chosen),
                            r["time_ms"],
                            int(r["crossed"]),
                            int(r["held"]),
                            int(r["strict"]),
                            r["margin"],
                            r["reason"],
                            r["design_sha256"],
                        ]
                    )
    comparisons = {
        k: totals([r[k] for rows in matches.values() for r in rows]) for k in [*PROGRAMS, "selected"]
    }
    counts = totals(
        [
            r
            for n, group in challenges.items()
            for name in FRAMES
            for p in PROGRAMS
            if policies[n]["checks"][name + "/" + p]["screen"]
            for r in group[name][p]
        ]
    )
    overall = comparisons["selected"]
    d = {
        "scope": "New simulated settings on the same three course options. Independent of the design screens.",
        "screen_sha256": frozen["screen_sha256"],
        "choices_sha256": sha(CHOICES),
        "challenge_sha256": sha(DATA),
        "physical_trials": 0,
        "physical_pass": None,
        "assigned_drawings": len(ANGLES),
        "served_drawings": len(matches),
        "assigned_settings": 18,
        "selected_strict_successes": overall["strict"],
        "unserved_settings": 18 - overall["tests"],
        "false_strict_passes_on_selected": overall["tests"] - overall["strict"],
        "every_passing_combination": counts,
        "design_runs": 54,
        "evaluation_runs": len(records),
        "by_drawing": policies,
        "on_selected_frames": comparisons,
        "paired": [paired(matches, "selected", arm) for arm in PROGRAMS],
    }
    require(len(records) == 108, "wrong run count")
    save(out / "commission-results.json", d)
    with (out / "commission.csv").open("w", newline="") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(
            [
                "angle_tenths",
                "setting",
                "layout",
                "mode",
                "screen_pass",
                "selected",
                "ms",
                "crossed",
                "held",
                "extra_margin",
                "min_last_mm",
                "reason",
                "design_sha256",
            ]
        )
        w.writerows(records)
    print("COMMISSION", digest(d), len(matches), overall)
    print("PAIRED", d["paired"])
    return d


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "out/commission-report")
    args = p.parse_args()
    if args.merge:
        merge(args.merge)
    report(args.out)
