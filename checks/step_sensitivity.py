"""Check the finer numerical sample without selecting a favorable step or an invented reply.

Fixed-choice sensitivity conditions on the original actions. Adaptive replay
recomputes the camera and decision. A missing second completion is bracketed
by failure and any possible success remaining in the approved language.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import sys
import argparse
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.agreement_eval import POLICIES, CACHES
from checks.rescue import ALL, Bench, guarded
from checks.short_deck import cells
from forge.agreement import HOME, Policy
from forge.coder import Generator, run_episode, library
from forge.evaluate import ARMS
from forge.io import ROOT, STUDY, read, require, save, digest


def assess(folder, extra=None, live=False):
    episodes = read(HOME / "report.json")["episodes"]
    high = read(HOME / "half.json")
    original = read(HOME / "oracle.json")
    cache = {}
    for source in (*CACHES, "agreement/additional.json"):
        cache.update(read(STUDY / source))
    require(not extra or not set(extra) & cache.keys(), "do not replace recorded answers")
    additions = {} if extra is None else extra
    model = Generator({**cache, **additions}, live=live)
    used = set()

    def record(key):
        additions[key] = model.cache[key]
        save(folder / "fine-calls.json", additions)
        print("FINE_REPLY", json.dumps([key, additions[key]], separators=(",", ":")), flush=True)

    model.checkpoint = record
    policy = Policy()
    code, labels = library(folder / "inputs")
    prior = read(STUDY / "decision-bank.json")["prior"]
    _, readings = cells()
    stats = defaultdict(Counter)
    changed = []
    missing = []
    for r in episodes:
        key = f"{r['bench']}/{r['seed']}"
        if key not in high:
            continue
        arm = r["arm"]
        # All initial selections are observable here, including shared rejected
        # calls. A change in the first result ends fixed-choice comparability.
        first = r["tries"][0]
        a, b = original[key][first], high[key][first]
        require(a["passed"] == b["passed"], "first verdict changed, do not replay fixed actions")
        same = any(high[key][k]["passed"] for k in r["tries"])
        if same != r["success"]:
            changed.append([key, arm, r["tries"][-1], r["success"], same])
        s = stats[arm]
        s.update(
            episodes=1,
            original=int(r["success"]),
            fixed=int(same),
            changed_track=int(a["track_px"] != b["track_px"]),
            changed_arrival=int(a["approach_frame"] != b["approach_frame"]),
        )
        lab = Bench(high[key], readings[key])
        args = arm, r["seed"], code, labels, model, lab, prior
        try:
            if arm in ARMS:
                replay = run_episode(*args)
            else:
                replay = guarded(*args, policy=None if arm in ALL else policy)
        except ValueError as ex:
            if live or extra is not None or not str(ex).startswith("missing cached completion "):
                raise
            require(lab.tried == [first] and not lab.winner, "unknown first response")
            ceiling = int(any(w["passed"] for w in high[key].values()))
            s.update(unknown=1, upper=ceiling)
            missing.append([key, arm, ceiling])
        else:
            require(replay["tries"][0] == first, "nonidentical start")
            used.update(replay["model_calls"])
            hit = int(replay["success"])
            s.update(replayed=1, lower=hit, upper=hit, changed_action=int(replay["tries"] != r["tries"]))
    require(set(stats) == set(POLICIES) and all(v["episodes"] == 12 for v in stats.values()), "missing arm")
    require(set(additions) <= used, "unneeded numerical replies")
    return {
        "verdict_changes_on_selected_paths": changed,
        "unknown_continuations": missing,
        "per_arm": {k: dict(v) for k, v in stats.items()},
    }


def complete(folder):
    fresh = {}
    result = assess(folder, extra=fresh, live=True)
    print("FINE_COMPLETE", digest(fresh), digest(result), len(fresh), flush=True)
    save(folder / "complete.json", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "out/step-check")
    args = p.parse_args()
    result = assess(args.out)
    save(args.out / "results.json", result)
    if (HOME / "step-sensitivity.json").exists():
        require(result == read(HOME / "step-sensitivity.json"), "changed time-step estimates")
    if (HOME / "fine-calls.json").exists():
        result = assess(args.out, extra=read(HOME / "fine-calls.json"))
        require(result == read(HOME / "fine-replay.json"), "time step replay drift")
        save(args.out / "complete.json", result)
    for arm, r in result["per_arm"].items():
        print(arm, r["original"], r["fixed"], r.get("replayed", 0), (r.get("lower", 0), r.get("upper", 0)))
