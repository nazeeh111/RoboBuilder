"""Only this evaluation stage opens changed-gain measurements. Metrics use the native units of each rig."""

from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from checks.joint.archives import ROOT_DATA, load
from checks.joint.forecast import ARMS, KEYS, LIMIT, PRICE, allocation, lock
from forge.io import ROOT, digest, read, require, save, sha

HERE = ROOT / "study/joint"
CAL = HERE / "calibration.json"
MODES = ("same", "move")
TARGETS = (2, 5, 10)
DEG = 180 / np.pi


def avg(x):
    return float(np.mean(x))


def group(rows, key):
    tab = defaultdict(list)
    for r in rows:
        tab[r[key]].append(r)
    return dict(sorted(tab.items()))


def round6(x):
    return round(float(x), 6)


def validate(folder, forecast, stage):
    d = read(forecast / "forecast.json")
    require(
        d["files"] == lock() and d["stage"] == stage and d["methods"] == list(KEYS),
        "incorrect forecast receipt",
    )
    assignments, stats = allocation(folder, stage)
    require(stats == d["counts"] and len(assignments) == len(d["records"]), "missing predictions")
    for i, (mode, name, profile, start, z, target, gains, ids, extra) in enumerate(assignments):
        key = f"{i:03}.npy"
        item = d["records"][key]
        require(
            (item["setup"], item["profile"], item["mode"], item["start"], item["targets"])
            == (name, profile, mode, start, ids)
            and item["gains"] == [list(g) for g in gains],
            "incorrect assignment",
        )
        require(item["sha256"] == sha(forecast / key), "changed prediction")
        require(set(item["decisions"]) == (set(ARMS) if mode == "same" else set()), "wrong arms")
        for opt in item["decisions"].values():
            require(opt["probe"] is None or opt["probe"] in [s[0] for s in extra], "probe was a target")
            require(opt["candidate"] is None or 0 <= opt["candidate"] < len(gains), "unknown choice")
    return d, assignments


def compare(folder, forecast, stage):
    receipt, cases = validate(folder, forecast, stage)
    # No target data is loaded until every file has been accounted for.
    meta, tracks = load(folder, stage)
    predictions, decisions, blocked = [], [], Counter()
    for path, case in zip(sorted(receipt["records"]), cases, strict=True):
        mode, name, profile, origin, z, _target, gains, ids, _extra = case
        data = receipt["records"][path]
        traces = np.load(forecast / path, allow_pickle=False)
        require(
            traces.shape == (len(KEYS), len(gains), len(z.command)) and np.isfinite(traces).all(),
            "wrong shape",
        )
        tracking = DEG * np.mean(abs(traces - z.command), axis=-1)
        require(
            np.max(abs(np.array(data["tracking_rad"]) * DEG - tracking)) < 0.000001, "different planned loss"
        )
        base = avg(abs(z.position - z.command)) * DEG
        heading = {
            "setup": name,
            "device": name.split("-")[0],
            "motion": profile,
            "mode": mode,
            "reference": origin,
        }
        measured = []
        for i, (settings, keys) in enumerate(zip(gains, ids, strict=True)):
            observed = []
            for k in keys:
                if meta[k]["status"] != "complete":
                    blocked[meta[k]["status"]] += 1
                    continue
                u, q = tracks[k]
                true_loss = DEG * avg(abs(u - q))
                observed.append(true_loss)
                state = {
                    **heading,
                    "record": k,
                    "kp": settings[0],
                    "kd": settings[1],
                    "first_deg": base,
                    "real_deg": true_loss,
                    "input_delta_deg": DEG * avg(abs(u - z.command)),
                    "scale_deg": DEG * data["scale"][i],
                }
                for j, method in enumerate(KEYS):
                    pred = float(tracking[j, i])
                    predictions.append(
                        {
                            **state,
                            "method": method,
                            "forecast_deg": pred,
                            "mae_deg": DEG * avg(abs(q - traces[j, i])),
                            "loss_error_deg": abs(true_loss - pred),
                            "same_direction": int((base - pred) * (base - true_loss) > 0),
                        }
                    )
            measured.append(avg(observed) if observed else None)
        if not all(m is not None for m in measured):
            blocked["incomplete choice sets"] += 1
            continue
        best = min(measured)
        highest = max(range(len(gains)), key=lambda i: (gains[i][0], -gains[i][1]))
        for name_i, which in [(m, int(np.argmin(tracking[j]))) for j, m in enumerate(KEYS)] + [
            ("highest", highest)
        ]:
            decisions.append(
                {
                    **heading,
                    "rule": name_i,
                    "first_deg": base,
                    "best_deg": best,
                    "chosen": which,
                    "selected_deg": measured[which],
                    "regret_deg": measured[which] - best,
                    "probe": 0,
                    "cost_deg": measured[which],
                    "refused": 0,
                }
            )
        for policy, action in data["decisions"].items():
            acquired = int(action["probe"] is not None)
            which = action["candidate"]
            loss = measured[which] if which is not None else LIMIT * DEG
            charge = loss + PRICE * DEG * acquired
            decisions.append(
                {
                    **heading,
                    "rule": "probe_" + policy,
                    "first_deg": base,
                    "best_deg": best,
                    "chosen": which,
                    "selected_deg": None if which is None else loss,
                    "regret_deg": charge - min(best, LIMIT * DEG),
                    "probe": acquired,
                    "cost_deg": charge,
                    "refused": int(action["rejected"]),
                }
            )
    return predictions, decisions, dict(blocked), receipt


def calibrate(rows):
    result = {}
    for mode in MODES:
        groups = group([r for r in rows if r["method"] == "transport" and r["mode"] == mode], "setup")
        require(len(groups) >= 8, "too few development groups")
        ranked = sorted(
            ((r["real_deg"] - r["forecast_deg"]) / r["scale_deg"], 1 / len(g) / len(groups))
            for g in groups.values()
            for r in g
        )
        # A compact deterministic weighted empirical distribution, grouped by rig.
        bins = np.linspace(0.005, 0.995, 100)
        w = np.array(ranked)
        result[mode] = {
            "groups": len(groups),
            "residuals": [round6(q) for q in w[np.searchsorted(np.cumsum(w[:, 1]), bins), 0]],
            "base_rates": {
                str(t): round6(avg([avg([r["real_deg"] <= t for r in a]) for a in groups.values()]))
                for t in TARGETS
            },
        }
    return result


def calibrate_forecasts(rows, cal):
    for r in rows:
        samples = r["forecast_deg"] + r["scale_deg"] * np.array(cal[r["mode"]]["residuals"])
        lo, hi = max(0.0, samples[4]), max(0.0, samples[95])
        r.update(lo=lo, hi=hi, inside=int(lo <= r["real_deg"] <= hi), width=hi - lo)
        for t in TARGETS:
            r[f"prob_{t}"] = avg(samples <= t)


def grouped_contrast(rows, value, arm, a, b):
    # Resample the same whole setups for both policies. Each device keeps its own count.
    rng = np.random.default_rng(2183)
    point = 0.0
    count = 0
    dist = np.zeros(4096)
    for block in group(rows, "device").values():
        scores = []
        for items in group(block, "setup").values():
            x = [r[value] for r in items if r[arm] == a]
            y = [r[value] for r in items if r[arm] == b]
            require(len(x) == len(y) > 0, "unpaired contrast")
            scores.append(avg(x) - avg(y))
        n = len(scores)
        dist += np.sum(rng.choice(scores, size=(4096, n)), axis=1)
        point += sum(scores)
        count += n
    return {
        "a": a,
        "b": b,
        "outcome": value,
        "mean": round6(point / count),
        "interval": [round6(v) for v in np.percentile(dist / count, [2.5, 97.5])],
    }


def errors(rows):
    rigs = group(rows, "setup")
    out = {"n": len(rows), "setups": len(rigs)}
    for k in ("mae_deg", "loss_error_deg", "same_direction", "input_delta_deg"):
        out[k] = round6(avg([r[k] for r in rows]))
        out["group_" + k] = round6(avg([avg([r[k] for r in g]) for g in rigs.values()]))
    out["calls"] = {}
    for t in TARGETS:
        ok = [r for r in rows if r["forecast_deg"] <= t]
        out["calls"][str(t)] = {
            "actual": sum(r["real_deg"] <= t for r in rows),
            "passes": len(ok),
            "false_passes": sum(r["real_deg"] > t for r in ok),
            "missed_passes": sum(r["real_deg"] <= t < r["forecast_deg"] for r in rows),
        }
    return out


def uncertainty(rows, cal):
    return {
        "coverage": round6(avg([r["inside"] for r in rows])),
        "interval_width_deg": round6(avg([r["width"] for r in rows])),
        "reliability": {
            str(t): {
                k: round6(
                    avg(
                        [
                            (
                                (r[f"prob_{t}"] if k == "brier" else cal[r["mode"]]["base_rates"][str(t)])
                                - int(r["real_deg"] <= t)
                            )
                            ** 2
                            for r in rows
                        ]
                    )
                )
                for k in ("brier", "base")
            }
            for t in TARGETS
        },
    }


def chosen(rows):
    issued = [r for r in rows if r["chosen"] is not None]
    data = {
        "assigned": len(rows),
        "issued": len(issued),
        "probes": sum(r["probe"] for r in rows),
        "unexpected": sum(r["refused"] for r in rows),
        "cost_deg": round6(avg([r["cost_deg"] for r in rows])),
        "regret_deg": round6(avg([r["regret_deg"] for r in rows])),
        "tracking_deg": round6(avg([r["selected_deg"] for r in issued])) if issued else None,
    }
    for t in TARGETS:
        data[str(t)] = {
            "target_deg": t,
            "first_misses": sum(r["first_deg"] > t for r in rows),
            "possible": sum(r["best_deg"] <= t < r["first_deg"] for r in rows),
            "saves": sum(r["selected_deg"] <= t < r["first_deg"] for r in issued),
            "lost": sum(r["first_deg"] <= t < r["selected_deg"] for r in issued),
            "meets": sum(r["selected_deg"] <= t for r in issued),
        }
    return data


def block(records, decisions, cal, mode):
    options = group(records, "method")
    task = group(decisions, "rule")
    ans = {
        "predict": {k: errors(v) for k, v in options.items()},
        "uncertainty_transport": uncertainty(options["transport"], cal),
        "actions": {k: chosen(v) for k, v in task.items()},
        "paired": [
            grouped_contrast(records, "mae_deg", "method", "transport", k)
            for k in ("scaled", "nominal", "coulomb", "single", "ensemble")
        ]
        + [grouped_contrast(decisions, "regret_deg", "rule", "transport", "highest")],
        "devices": {
            k: {m: errors(g) for m, g in group(v, "method").items()}
            for k, v in group(records, "device").items()
        },
    }
    if mode == "same":
        ans["paired"].extend(
            grouped_contrast(decisions, "cost_deg", "rule", "probe_decision", "probe_" + k)
            for k in ("none", "fixed", "spread")
        )
    return ans


def write_csv(path, rows):
    fields = list(rows[0])
    with path.open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: round6(v) if isinstance(v, (float, np.floating)) else v for k, v in r.items()})


def report(folder, forecast, stage, out):
    require(not out.exists() and not out.is_symlink(), "use a fresh score directory")
    rows, decisions, blocked, ticket = compare(folder, forecast, stage)
    cal = calibrate(rows) if stage == "dev" else read(CAL)
    calibrate_forecasts(rows, cal)
    info = {
        "scope": "Retrospective physical forecasts. No hardware operated.",
        "stage": stage,
        "cost": "A stop costs 5 degrees and a measurement 0.1 degree in the decision loss.",
        "records": ticket["counts"],
        "blocked": blocked,
        "ticket": digest(ticket),
        "simulations": ticket["simulations"],
        "calibration": digest(cal),
        "new_builds": 0,
        "by_mode": {},
    }
    for mode in MODES:
        data = block(
            [r for r in rows if r["mode"] == mode], [r for r in decisions if r["mode"] == mode], cal, mode
        )
        info["by_mode"][mode] = data
        print(
            mode,
            data["predict"]["transport"]["n"],
            "mae deg",
            {k: v["group_mae_deg"] for k, v in data["predict"].items()},
            flush=True,
        )
        print(mode, "choice deg", {k: v["cost_deg"] for k, v in data["actions"].items()}, flush=True)
    save(out / "results.json", info)
    if stage == "dev":
        save(out / "calibration.json", cal)
    write_csv(out / "changes.csv", rows)
    write_csv(out / "choices.csv", decisions)
    return info


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("dev", "transfer", "last"))
    p.add_argument("--folder", default=ROOT_DATA, type=Path)
    p.add_argument("--forecast", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    report(a.folder, a.forecast, a.stage, a.out)
