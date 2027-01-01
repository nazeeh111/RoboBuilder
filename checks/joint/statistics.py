"""Paired repair comparisons. Each case is a cluster, with repeated loads and engines."""

from __future__ import annotations

from collections import defaultdict
from math import isfinite

import numpy as np

from forge.io import require

DRAWS = 4096
SEED = 2471
PRIMARY = "adaptive"
ENGINES = {"box": "Box2D", "mj": "MuJoCo"}


def _ratio(total, n):
    return round(float(total / n), 6) if n else None


def _trial(r):
    return r["case"], r["load"]


def _index(rows):
    """Reject silently missing pairs, disagreements in assignments and duplicate grades."""
    grid = defaultdict(dict)
    families, before, decisions = {}, {}, {}
    for r in rows:
        t = _trial(r)
        engine, method = r["engine"], r["method"]
        require(engine in ENGINES and t not in grid[engine, method], "duplicate or unknown judge")
        require(families.setdefault(r["case"], r["family"]) == r["family"], "changed case family")
        require(before.setdefault((engine, t), r["baseline"]) == r["baseline"], "unmatched baseline")
        require(all(type(r[k]) is bool for k in ("passed", "attempt", "baseline")), "expected Boolean grades")
        require(all(isfinite(r[k]) and r[k] >= 0 for k in ("price", "probe", "miss")), "invalid costs")
        require(
            r["parts"] in (0, 1, 2) and (r["predicted"] is None or 0 <= r["predicted"] <= 1),
            "invalid proposal",
        )
        require(r["attempt"] or not (r["parts"] or r["price"] or r["passed"]), "stop coded as a run")
        spec = tuple(r[k] for k in ("attempt", "parts", "price", "probe", "predicted", "miss"))
        require(decisions.setdefault((method, t), spec) == spec, "decision differs by engine")
        grid[engine, method][t] = r
    methods = sorted({m for _, m in grid})
    require(PRIMARY in methods, "missing primary method")
    trials = sorted(set().union(*(set(x) for x in grid.values())))
    engines = sorted({e for e, _ in grid})
    require(all(sorted(grid[e, m]) == trials for e in engines for m in methods), "missing paired grades")
    return grid, methods, engines, trials, families


def _cost(r):
    return r["price"] + r["probe"] + (0.0 if r["passed"] else r["miss"])


def _metrics(rows, attainable):
    n = len(rows)
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["case"]].append(r["passed"])
    attempts = [r for r in rows if r["attempt"]]
    forecasts = [r for r in attempts if r["predicted"] is not None]
    calls = [r for r in forecasts if r["predicted"] == 1]
    passes = sum(r["passed"] for r in rows)
    waste = sum(r["parts"] > 0 and not r["passed"] for r in rows)
    spend = sum(r["price"] + r["probe"] for r in rows)
    penalty = sum(r["miss"] for r in rows if not r["passed"])
    return {
        "assigned": n,
        "rigs": len(grouped),
        "all_pass_rigs": sum(all(v) for v in grouped.values()),
        "equal_rig_fraction": _ratio(sum(sum(v) / len(v) for v in grouped.values()), len(grouped)),
        "passed": passes,
        "fraction": _ratio(passes, n),
        "attempts": len(attempts),
        "stops": n - len(attempts),
        "attainable": sum(_trial(r) in attainable for r in rows),
        "avoidable_stops": sum(not r["attempt"] and _trial(r) in attainable for r in rows),
        "paid_probes": sum(r["probe"] > 0 for r in rows),
        "rebuilds": sum(r["parts"] > 0 for r in rows),
        "springs": sum(r["parts"] for r in rows),
        "wasted": waste,
        "attempts_per_success": _ratio(len(attempts), passes),
        "spend_per_success": _ratio(spend, passes),
        "spend": round(spend, 6),
        "mean_cost": _ratio(spend + penalty, n),
        "mean_cost_by_miss_multiplier": {
            str(k): _ratio(spend + penalty * k, n) for k in (0.25, 0.5, 1, 2, 4)
        },
        "forecasts": len(forecasts),
        "unanimous": len(calls),
        "false_passes": sum(not r["passed"] for r in calls),
        "false_majority": sum(r["predicted"] >= 0.5 and not r["passed"] for r in forecasts),
        "vote_brier": _ratio(
            sum((r["predicted"] - int(r["passed"])) ** 2 for r in forecasts), len(forecasts)
        ),
    }


def _paired(table, methods, trials, families):
    """Ratio of totals with identical case multiplicities across methods and loads."""
    ids = sorted(families)
    which = {c: i for i, c in enumerate(ids)}
    rng = np.random.default_rng(SEED)
    multiplicity = np.zeros((DRAWS, len(ids)))
    for family in sorted(set(families.values())):
        cols = [which[c] for c in ids if families[c] == family]
        n = len(cols)
        multiplicity[:, cols] = rng.multinomial(n, np.full(n, 1 / n), size=DRAWS)
    failures = [t for t in trials if not table[PRIMARY][t]["baseline"]]
    nfail = np.bincount([which[t[0]] for t in failures], minlength=len(ids))
    counts = multiplicity @ nfail

    def outcomes(method):
        values = np.zeros((len(ids), 3))
        for t in failures:
            r = table[method][t]
            values[which[t[0]]] += (r["passed"], r["parts"] > 0 and not r["passed"], _cost(r))
        return values

    def interval(values):
        if not failures:
            return None
        sample = counts > 0
        scores = multiplicity[sample] @ values / counts[sample, None]
        lo, hi = np.percentile(scores, [2.5, 97.5], axis=0)
        return {
            k: {
                "mean": _ratio(values[:, j].sum(), len(failures)),
                "interval": [round(float(lo[j]), 6), round(float(hi[j]), 6)],
            }
            for j, k in enumerate(("rescue", "waste", "cost"))
        }

    first = outcomes(PRIMARY)
    return {
        "cases_with_failures": int(np.count_nonzero(nfail)),
        "valid_draws": int(np.count_nonzero(counts)),
        "adaptive": interval(first),
        "adaptive_minus": {m: interval(first - outcomes(m)) for m in methods if m != PRIMARY},
    }


def _transfer(box, mj, trials):
    paired = [t for t in trials if box[t]["attempt"]]

    def successes(source, other):
        return [t for t in paired if source[t]["passed"] and not other[t]["passed"]]

    box_only, mj_only = successes(box, mj), successes(mj, box)
    rejected = [t for t in paired if not box[t]["passed"] and not mj[t]["passed"]]
    false = [t for t in rejected if box[t]["predicted"] == 1]
    return {
        "attempts": len(paired),
        "box_only": len(box_only),
        "mj_only": len(mj_only),
        "both_pass": len(paired) - len(box_only) - len(mj_only) - len(rejected),
        "both_fail": len(rejected),
        "unanimous_both_fail": len(false),
        "examples": {
            name: [list(t) for t in values[:3]]
            for name, values in (("box_only", box_only), ("mj_only", mj_only), ("unanimous_both_fail", false))
        },
    }


def summarize(rows: list[dict]) -> dict:
    grid, methods, engines, trials, families = _index(rows)
    result = {"cases": len(families), "trials": len(trials), "draws": DRAWS, "seed": SEED, "engines": {}}
    for engine in engines:
        table = {m: grid[engine, m] for m in methods}
        attainable = {t for t in trials if any(table[m][t]["passed"] for m in methods)}
        misses = [t for t in trials if not table[PRIMARY][t]["baseline"]]

        def report(subset, table=table, attainable=attainable):
            return {m: _metrics([table[m][t] for t in subset], attainable) for m in methods}

        result["engines"][engine] = {
            "all": report(trials),
            "failures": report(misses),
            "families": {
                fam: report([t for t in misses if families[t[0]] == fam])
                for fam in sorted(set(families.values()))
            },
            "paired": _paired(table, methods, trials, families),
        }
    if len(engines) == 2:
        result["transfer"] = {m: _transfer(grid["box", m], grid["mj", m], trials) for m in methods}
    return result


def _difference(d):
    if d is None:
        return "—"
    mean = d["rescue"]["mean"] * 100
    lo, hi = (v * 100 for v in d["rescue"]["interval"])
    return f"{mean:+.1f} [{lo:+.1f}, {hi:+.1f}]"


def markdown(summary: dict) -> str:
    lines = [
        "# Repairs under hidden loads",
        "",
        (
            f"Simulation only. Each engine judged the same {summary['trials']} load settings "
            f"on {summary['cases']} rigs. The engines are paired checks of the same proposals."
        ),
        "",
        (
            "The first column of counts includes every assignment. Subsequent columns concern "
            "initial failures only. A stop earns no rescue. A wasted rebuild installs one or more "
            "springs and fails. False passes count unanimous model passes that fail the judge, "
            "out of attempted unanimous passes. Cost includes parts, readings and a miss charge "
            "for every failure or stop. All costs use the task's units."
        ),
        "",
        (
            "Differences are adaptive minus the listed rule in percentage points of rescues. "
            f"The 95% percentile intervals use {summary['draws']:,} paired resamples of entire rigs "
            "within families, keeping their loads together. They describe this suite with its "
            "fixed family mix. Small groups and identical outcomes can give narrow intervals. "
            "Comparisons are descriptive, without a correction for multiple comparisons."
        ),
    ]
    for engine, section in summary["engines"].items():
        group = section["failures"]
        adaptive = group[PRIMARY]
        lines.extend(
            [
                "",
                f"## {ENGINES[engine]}",
                "",
                (
                    f"{adaptive['assigned']} initial failures. At least one evaluated choice succeeded on "
                    f"{adaptive['attainable']} of them. This is a hindsight comparison among submitted choices."
                ),
                "",
                "| Rule | All passes | Rescues | Stops | Paid readings | Wasted / built | False / unanimous | Mean cost | Rescue difference [95%] |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for name in [PRIMARY, *sorted(group.keys() - {PRIMARY})]:
            d = group[name]
            diff = section["paired"]["adaptive_minus"].get(name)
            cost = "—" if d["mean_cost"] is None else f"{d['mean_cost']:.2f}"
            lines.append(
                f"| {name} | {section['all'][name]['passed']} | {d['passed']} | {d['stops']} | "
                f"{d['paid_probes']} | {d['wasted']} / {d['rebuilds']} | {d['false_passes']} / {d['unanimous']} | "
                f"{cost} | {_difference(diff)} |"
            )
        lines.extend(
            [
                "",
                "Adaptive rescues by family, including stops in the denominator, were "
                + ", ".join(
                    f"{fam} {v[PRIMARY]['passed']}/{v[PRIMARY]['assigned']}"
                    for fam, v in section["families"].items()
                )
                + f". Another rule rescued {adaptive['avoidable_stops']} of the loads where adaptive stopped.",
            ]
        )
        if adaptive["assigned"]:
            lines.append(
                f"Adaptive rescued all failed loads on {adaptive['all_pass_rigs']}/{adaptive['rigs']} "
                f"eligible rigs. Weighting these rigs equally gives {100 * adaptive['equal_rig_fraction']:.1f}% "
                f"rescued, versus {100 * adaptive['fraction']:.1f}% with equal weight per failed load."
            )
            costs = {k: v["mean_cost_by_miss_multiplier"] for k, v in group.items()}
            winners = []
            for factor in ("0.25", "1", "4"):
                best = min(values[factor] for values in costs.values())
                tied = ", ".join(k for k, v in costs.items() if v[factor] == best)
                winners.append(f"{tied} at {factor}× ({best:.2f})")
            lines.extend(
                [
                    "",
                    "Holding decisions fixed and varying the failure charge, "
                    "the lowest observed mean costs came from " + " · ".join(winners) + ".",
                ]
            )
    if "transfer" in summary:
        lines.extend(
            [
                "",
                "## Where the engines disagree",
                "",
                (
                    "All attempts, including any initially successful runs. The final column is a subset of joint failures. "
                    "Even agreement between both judges gives no physical success label."
                ),
                "",
                "| Rule | Both pass | Box2D only | MuJoCo only | Both fail | Both reject a unanimous forecast |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for name, d in summary["transfer"].items():
            lines.append(
                f"| {name} | {d['both_pass']} | {d['box_only']} | {d['mj_only']} | "
                f"{d['both_fail']} | {d['unanimous_both_fail']} |"
            )
    return "\n".join(lines) + "\n"
