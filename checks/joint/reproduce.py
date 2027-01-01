"""Check the published servo study, optionally regrade the original physical recordings."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

from forge.io import ROOT, digest, read, require, sha

STUDY = ROOT / "study/joint"
ARCHIVE = STUDY / "Predictions.zip"
HASH = "a0fd12bc13fa343c6add4b9061985eefed8d09efcdfe32a1bc4c0dcac9a7703b"
STAGES = ("dev", "transfer", "last")


def check_rows(z, stage, ticket, result):
    """Crosswalk each published change to its earlier prediction. No arrays are in the ZIP."""
    changes = list(csv.DictReader(io.StringIO(z.read(stage + "/changes.csv").decode())))
    choices = list(csv.DictReader(io.StringIO(z.read(stage + "/choices.csv").decode())))
    methods = ticket["methods"]
    records = list(ticket["records"].values())
    queries = {key for r in records for a in r["decisions"].values() if (key := a["probe"])}
    starts = {r["start"] for r in records}
    expected = {}
    for r in records:
        for i, targets in enumerate(r["targets"]):
            for key in targets:
                for j, method in enumerate(methods):
                    k = r["mode"], key, method
                    require(k not in expected, "repeated forecast")
                    expected[k] = r, i, math.degrees(r["tracking_rad"][j][i])
    targets = {k[1] for k in expected}
    counts = ticket["counts"]
    require(
        not (targets & (starts | queries))
        and len(starts) == counts["references"]
        and len(targets) == counts["unique_targets"]
        and digest(sorted(targets)) == counts["target_id_hash"],
        "incorrect assignment or observation leakage",
    )
    by_rig = {}
    for item in changes:
        mode, key, method = item["mode"], item["record"], item["method"]
        r, i, forecast = expected.pop((mode, key, method))
        require(
            (r["setup"], r["profile"], r["start"]) == (item["setup"], item["motion"], item["reference"])
            and all(
                abs(g - float(item[a])) <= 5.01e-7 for g, a in zip(r["gains"][i], ("kp", "kd"), strict=True)
            )
            and abs(forecast - float(item["forecast_deg"])) < 1e-6,
            "published change does not match the filed forecast",
        )
        by_rig[mode, key] = r["setup"]
    require(not expected, "missing results")
    ref = json.loads(z.read(f"{stage}/{stage}-bam.json"))
    for scores in ref["results"].values():
        require(len(scores["records"]) == len(by_rig), "missing BAM comparison")
        require({(m, k) for k, m, _ in scores["records"]} == set(by_rig), "different BAM targets")
    for mode in ("same", "move"):
        report = result["by_mode"][mode]
        selected = [r for r in choices if r["mode"] == mode]
        pairs = {(r["setup"], r["profile"], r["start"]) for r in records if r["mode"] == mode}
        require(
            len(selected) == len(pairs) * len(report["actions"])
            and {(r["setup"], r["motion"], r["reference"], r["rule"]) for r in selected}
            == {(*k, rule) for k in pairs for rule in report["actions"]},
            "different decision set",
        )
        for method, data in report["predict"].items():
            rows = [r for r in changes if r["mode"] == mode and r["method"] == method]
            rigs = defaultdict(list)
            for r in rows:
                rigs[r["setup"]].append(float(r["mae_deg"]))
            require(
                len(rows) == data["n"]
                and len(rigs) == data["setups"]
                and abs(mean(map(mean, rigs.values())) - data["group_mae_deg"]) < 1.01e-6,
                "incorrect setup-weighted errors",
            )
        t = report["predict"]["transport"]
        print(f"{stage:8} {mode:4}  {t['n']:3} logs  {t['setups']:2} setups  {t['group_mae_deg']:.6f} deg")
        if mode == "same":
            actions = report["actions"]
            comparison = {(r["rule"], r["setup"], r["motion"]): r["chosen"] for r in selected}
            ties = sum(
                comparison["transport", name, motion] == comparison["highest", name, motion]
                for name, motion, _ in pairs
            )
            for rule in ("transport", "highest"):
                rows = [r for r in selected if r["rule"] == rule]
                saves = sum(float(r["selected_deg"]) <= 5 < float(r["first_deg"]) for r in rows)
                require(saves == actions[rule]["5"]["saves"], "different five-degree recoveries")
            print(
                f"  5 deg recoveries (transport / highest P) {actions['transport']['5']['saves']} / "
                f"{actions['highest']['5']['saves']}, same choice {ties}/{len(pairs)}"
            )
    return targets, starts | queries, changes, choices, ref


def audit():
    require(sha(ARCHIVE) == HASH, "changed Predictions.zip")
    calibration = digest(read(STUDY / "calibration.json"))
    observed, hidden, verified = set(), set(), {}
    with ZipFile(ARCHIVE) as z:
        for stage in STAGES:
            t = read(STUDY / f"{stage}-forecast.json")
            result = json.loads(z.read(f"{stage}/results.json"))
            require(
                t["stage"] == stage == result["stage"]
                and not result["blocked"]
                and digest(t) == result["ticket"]
                and result["records"] == t["counts"]
                and result["calibration"] == calibration
                and t["simulations"] == result["simulations"],
                "receipt does not match outcomes",
            )
            require(
                all(sha(ROOT / name) == value for name, value in t["files"].items()), "changed frozen method"
            )
            targets, sources, changes, choices, ref = check_rows(z, stage, t, result)
            require(not targets & hidden, "target shared between splits")
            observed.update(sources)
            hidden.update(targets)
            verified[stage] = t, result, changes, choices, ref
    require(not observed & hidden, "a changed response was used as an observation")
    print(f"Verified published files and receipts for {len(hidden)} distinct changed responses.")
    return verified


def match(a, b, path, tol=0.0):
    """Allow small absolute differences only in numeric cells, never in identities or decisions."""
    if isinstance(a, dict) and isinstance(b, dict):
        require(a.keys() == b.keys(), f"{path} fields differ")
        for k in a:
            match(a[k], b[k], f"{path}.{k}", 0.0 if k == "gains" else tol)
    elif isinstance(a, list) and isinstance(b, list):
        require(len(a) == len(b), f"{path} counts differ")
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            match(x, y, f"{path}[{i}]", tol)
    elif type(a) is float and type(b) is float:
        require(abs(a - b) <= tol, f"{path} changed by {abs(a - b)}")
    else:
        require(type(a) is type(b) and a == b, f"{path} differs")


def check_replay(folder, stage, verified, allow):
    from checks.joint import score

    t, result, changes, choices, _ = verified
    rows, decisions, blocked, replay = score.compare(folder, folder / ("fit" + stage), stage)
    different = sum(v["sha256"] != t["records"][k]["sha256"] for k, v in replay["records"].items())

    # score.compare already checked each recomputed file's own digest.
    # In relaxed mode, compare only its published summaries and discrete decisions.
    def summaries(ticket):
        return {
            **ticket,
            "records": {
                k: {field: value for field, value in r.items() if field != "sha256"}
                for k, r in ticket["records"].items()
            },
        }

    if allow:
        match(summaries(t), summaries(replay), stage, 1.1e-8)
    else:
        match(t, replay, stage)
    require(not blocked, "missing observations")
    cal = read(score.CAL)
    tol = 2.1e-6 if allow else 0.0
    if stage == "dev":
        match(cal, score.calibrate(rows), stage + ".calibration", tol)
    score.calibrate_forecasts(rows, cal)
    for table, expected in [(rows, changes), (decisions, choices)]:
        require(len(table) == len(expected), "missing rows")
        for i, (row, saved) in enumerate(zip(table, expected, strict=True)):
            require(row.keys() == saved.keys(), "missing columns")
            for k, v in row.items():
                path = f"{stage} row {i} {k}"
                if isinstance(v, float):
                    match(float(saved[k]), score.round6(v), path, tol)
                else:
                    match(saved[k], "" if v is None else str(v), path)
    for mode in score.MODES:
        by_mode = score.block(
            [r for r in rows if r["mode"] == mode], [r for r in decisions if r["mode"] == mode], cal, mode
        )
        match(result["by_mode"][mode], by_mode, f"{stage}.{mode}", tol)
    print(
        f"{stage}: regraded {len(rows)} forecast rows, {len(decisions)} choices. "
        f"{different}/{len(t['records'])} trajectory files differ bytewise."
    )


def reproduce(args):
    verified = audit()
    if args.folder is None:
        require(not (args.download or args.refit or args.bam_out or args.allow_roundoff), "supply --folder")
        return
    from checks.joint import archives, forecast, reference

    base = args.folder
    if args.refit:
        require(
            all(not (base / ("fit" + stage)).exists() for stage in STAGES), "use a fresh folder for --refit"
        )
    if args.bam_out:
        require(not args.bam_out.exists(), "choose a fresh directory for the BAM comparison")
    raw, streams = set(), set()
    for stage in STAGES:
        meta = archives.prepare(base, stage, args.download)["rows"]
        require(not raw.intersection(meta), "duplicate physical log")
        raw.update(meta)
        for record in meta.values():
            if "trace_sha" in record:
                key = record["trace_sha"]
                require(key not in streams, "duplicate normalized command and angle")
                streams.add(key)
    print(f"{len(raw)} distinct files, {len(streams)} distinct command and angle pairs")
    if args.refit:
        for stage in STAGES:
            forecast.predict(base, stage, base / ("fit" + stage), args.workers)
    for stage in STAGES:
        check_replay(base, stage, verified[stage], args.allow_roundoff)
    if args.bam_out:
        args.bam_out.mkdir(parents=True)
        for stage in STAGES:
            path = args.bam_out / (stage + "-bam.json")
            reference.run(base, stage, path)
            match(verified[stage][-1], read(path), stage + ".bam", 2.1e-6 if args.allow_roundoff else 0.0)
        print("Replayed both pre-calibrated BAM references.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--folder", type=Path, help="regrade saved fitdev, fittransfer and fitlast using local acquisitions"
    )
    p.add_argument("--download", action="store_true", help="fetch missing pinned archives from GitHub")
    p.add_argument(
        "--refit", action="store_true", help="recompute forecasts in a fresh folder before scoring"
    )
    p.add_argument("--workers", type=int, choices=range(1, 17), default=1)
    p.add_argument("--bam-out", type=Path, help="also replay pinned BAM from PYTHONPATH in a new directory")
    p.add_argument(
        "--allow-roundoff", action="store_true", help="compare numerical summaries instead of array identity"
    )
    reproduce(p.parse_args())
