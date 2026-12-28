"""Retrospective limits on what better feedback could rescue without changing parts.

Every arm has already acted. Read the hidden table only here, after verifying
that first decisions and the remaining four-call budget agree. Perfect knowledge
is an upper bound, never a competitive arm, a training feature or field evidence.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.ledger import hardware_map
from forge.io import ROOT, STUDY, digest, read, require, save

CASES = {
    "planar": ("linux/rescue.json", "rescue/oracle.json"),
    "spatial": ("spatial/refined/report.json", "spatial/refined/oracle.json"),
    "short": ("agreement/report.json", "agreement/oracle.json"),
}
LABELS = ("first", "retime", "either", "replace", "none", "no_slot")


def options(world, initial, identities, calls):
    require(1 <= calls <= 4, "unexpected initial cost")
    timing = sorted(k for k, v in world.items() if v["passed"] and identities[k] == identities[initial])
    changes = sorted(k for k, v in world.items() if v["passed"] and identities[k] != identities[initial])
    if world[initial]["passed"]:
        category = "first"
    elif not timing and not changes:
        category = "none"
    elif calls == 4:
        category = "no_slot"
    elif timing and changes:
        category = "either"
    else:
        category = "retime" if timing else "replace"
    return {
        "initial": initial,
        "calls_used": calls,
        "outcome": category,
        "same_hardware_passes": timing,
        "different_hardware_passes": changes,
    }


def bound(counts):
    """After fixing starts, the least resource-intensive successes use the same hardware first."""
    n = sum(counts.values())
    initial = counts["first"]
    same = counts["either"] + counts["retime"]
    table = []
    for rescued in range(same + counts["replace"] + 1):
        extra = max(0, rescued - same)
        total = initial + rescued
        table.append(
            {
                "successes": total,
                "replacements": extra,
                "tries": n + rescued,
                "wasted": n + extra - total,
                "cost": round(0.8 * (n + extra) + 0.2 * (n + rescued), 5),
            }
        )
    return table


def audit(report, oracle, identities, legal):
    first = {}
    by_policy = defaultdict(Counter)
    for e in report["episodes"]:
        name = f"{e['bench']}/{e['seed']}"
        world = oracle[name]
        require(set(world) == legal, "unexpected simulation coverage")
        tested, checks = e["tries"], e["official_checks"]
        require(
            [p for p in checks if p in legal] == tested
            and 0 < len(tested) <= 2
            and len(e["model_calls"]) <= 4
            and len(checks) <= len(e["model_calls"]),
            "invalid retry or code budget",
        )
        start = tested[0]
        used = checks.index(start) + 1
        if name not in first:
            first[name] = options(world, start, identities, used)
        room = first[name]
        require(room["initial"] == start and room["calls_used"] == used, "unpaired start")
        changed = len(tested) == 2 and identities[start] != identities[tested[-1]]
        won = any(world[k]["passed"] for k in tested)
        require(won == e["success"] and not any(world[k]["passed"] for k in tested[:-1]), "label drift")
        if len(tested) == 2:
            require(used < 4, "no remaining proposal")
        group = room["outcome"]
        by_policy[e["arm"]].update(
            successes=int(won),
            tries=len(tested),
            replacements=int(changed),
            readings=e["requests"],
            wasted=1 + int(changed) - int(won),
            futile_retries=int(group == "none" and len(tested) == 2),
            futile_rebuilds=int(group == "none" and changed),
            swap_only_wins=int(group == "replace" and won),
            same_available_misses=int(group in ("either", "retime") and not won),
            stops_with_route=int(group in ("either", "retime", "replace") and len(tested) == 1),
        )
    require(set(first) == set(oracle), "dropped settings")
    counts = Counter({key: 0 for key in LABELS})
    counts.update(x["outcome"] for x in first.values())
    frontier = bound(counts)
    for arm, m in by_policy.items():
        expected = report["summary"][arm]
        require(
            m["successes"] == expected["successes"]
            and m["wasted"] == expected["wasted_chassis"]
            and m["tries"] == expected["experiments"]
            and m["readings"] == expected["requests"]
            and m["replacements"] + len(oracle) == expected["new_chassis"],
            "inconsistent accounting",
        )
        best = next(r for r in frontier if r["successes"] == m["successes"])
        m["cost"] = round(0.8 * expected["new_chassis"] + 0.2 * m["tries"] + 0.1 * m["readings"], 5)
        require(abs(m["cost"] - expected["total_cost"]) < 1.0e-7, "cost drift")
        require(all(best[k] <= m[k] for k in ("cost", "replacements", "tries", "wasted")), "impossible bound")
    return {
        "oracle": digest(oracle),
        "n": len(oracle),
        "cases": first,
        "counts": dict(counts),
        "frontier": frontier,
        "policies": {k: dict(m) for k, m in by_policy.items()},
    }


def run():
    identities, approved = hardware_map()
    result = {
        k: audit(read(STUDY / ledger), read(STUDY / obs), identities, approved)
        for k, (ledger, obs) in CASES.items()
    }
    for name, r in result["planar"]["cases"].items():
        require(result["spatial"]["cases"][name]["initial"] == r["initial"], "changed paired task")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "out/opportunity.json")
    args = p.parse_args()
    data = run()
    save(args.out, data)
    frozen = STUDY / "agreement/opportunity.json"
    if frozen.is_file():
        require(data == read(frozen), "different recoverability estimates")
    for key, result in data.items():
        print(key, result["counts"], result["frontier"][-1])
    for key in ("direct", "learned", "guard_no_assay", "agreement"):
        print(key, data["short"]["policies"][key])
