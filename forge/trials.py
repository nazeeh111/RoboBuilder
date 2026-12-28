"""Audit the separately published attempt log, without fitting or changing gallery labels."""

from __future__ import annotations

from collections import Counter, defaultdict

from .evaluate import freeze_inputs, grouped, intervals, predictions, replay, resample
from .evidence import REF, dataset, key, records
from .io import STUDY, digest, read, require
from .policy import load_model
from .videos import load_signals

TRIALS = STUDY / "trials"
PROJECTION = "462dc4e3e7362418c415ea2049a93f3ebfe86ec6ca77cc17e9a28cc57c68b85e"


def source():
    data = read(TRIALS / "index.json")
    require(data["source"] == digest(read(TRIALS / "source.json")), "trial table revision changed")
    require(digest(data) == PROJECTION, "unverified trial index")
    return data


def binding(record, row):
    """Require identical full designs except for the optional title and description."""
    file = REF / record["path"]
    if not (
        row["crossed"] is True
        and row["sim_id"]
        and row["cross_time_s"] == record["sim_s"]
        and row["n_pieces"] == record["pieces"]
        and abs(row["mass_g"] - record["mass_g"]) <= 0.011
        and row["print_count"] == len(record["specs"])
        and (row["task"] == "Cross+Print") == file.name.endswith("print.json")
    ):
        return None
    body = read(file)
    value = digest({k: v for k, v in body.items() if k not in ("name", "description")})
    if value != row["physical"] or digest(body.get("motor_program")) != row["commands"]:
        return None
    return "byte" if row["design_sha256"] == record["design_sha256"] else "metadata"


def describe_attempts(attempts):
    """No imputation. Index zero must be present to claim a first take."""
    require(len({r["clip"] for r in attempts}) == len(attempts), "duplicate recording within build")
    by_try = {}
    for r in attempts:
        i = r["recorded_try"]
        require(type(i) is int and i >= 0 and i not in by_try, "ambiguous attempt order")
        require(r["label"] in (None, "pass", "fail"), "invalid verdict")
        require(r["clip"] and r["video"] and r["id"], "absent recording")
        by_try[i] = r["label"]
    observations = [label for label in by_try.values() if label]
    successes = observations.count("pass")
    known = len(observations)
    complete = bool(attempts) and known == len(attempts)
    return {
        "first": by_try.get(0),
        "any_pass": True if successes else False if complete else None,
        "all_pass": False if known > successes else True if complete else None,
        "tries": dict(sorted((str(i), x) for i, x in by_try.items())),
        "n": len(attempts),
        "labelled": known,
        "passed": successes,
    }


def joined(index):
    cat = records()
    records_by_path = index["designs"]
    log = index["trials"]
    early = {r["clip"] for r in log if r["use"] == "round1" and r["clip"]}
    observed = [r for r in log if r["use"] in ("benchmark", "hardware_loop")]
    require(len({r["id"] for r in observed}) == len(observed), "repeated trial ID")
    require(len({r["clip"] for r in observed}) == len(observed), "reuse within benchmark or retest")
    batch = grouped(observed, lambda r: r["path"])
    rejected = {}
    linked = {}
    for path, attempts in batch.items():
        if not path or path not in records_by_path:
            rejected[str(path)] = "missing or ambiguous design path"
            continue
        v = records_by_path[path]
        if v["task"] not in ("Cross", "Cross+Print", "Loop redesign"):
            rejected[path] = "out-of-scope task"
            continue
        if not v["sim_id"] or not all(
            r["identity"] and r["sim"] == v["sim_id"] and r["use"] == v["used_in"] for r in attempts
        ):
            rejected[path] = "trial and submission identity mismatch"
            continue
        linked[path] = describe_attempts(attempts)
    gallery = {v["id"]: v["crossed"] for split in ("development", "reserved") for v in dataset(split)[0]}
    initial, originals = {}, {}
    for path, attempts in linked.items():
        r = records_by_path[path]
        if r["used_in"] != "benchmark":
            continue
        agent = path.split("/")[1]
        k = key(r["obstacle"], int(r["level"][1:]), agent)
        match = binding(cat[k], r) if k in cat else None
        if not match:
            rejected[path] = "unverified exact submission"
            continue
        require(k not in initial and r["sim_id"] not in originals, "one-to-many submission join")
        originals[r["sim_id"]] = k
        early_count = sum(row["clip"] in early for row in batch[path])
        initial[k] = {
            "path": path,
            "match": match,
            "bench": cat[k]["bench"],
            "level": cat[k]["level"],
            "split": cat[k]["split"],
            "early_overlap": early_count,
            "gallery": gallery.get(k),
            **attempts,
        }
    redesigns = {}
    for path, v in records_by_path.items():
        if v["used_in"] != "hardware_loop":
            continue
        k = originals.get(v["original_sim_id"])
        if k:
            previous = records_by_path[initial[k]["path"]]
            require(all(v[f] == previous[f] for f in ("agent", "level", "obstacle")), "wrong loop parent")
            changes = {f: v[f] != previous[f] for f in ("hardware", "commands", "morphology")}
        else:
            changes = None
        redesigns[path] = {"original": k, "changed": changes, **linked.get(path, describe_attempts([]))}
    return initial, redesigns, rejected


def counts(items):
    first = [i for i in items if i["first"] is not None]
    gallery = [i for i in first if i["gallery"] is True]
    return {
        "builds": len(items),
        "byte_exact": sum(i["match"] == "byte" for i in items),
        "first_known": len(first),
        "first_pass": sum(i["first"] == "pass" for i in first),
        "any_pass": sum(i["any_pass"] is True for i in items),
        "all_pass": sum(i["all_pass"] is True for i in items),
        "attempts": sum(i["n"] for i in items),
        "labelled": sum(i["labelled"] for i in items),
        "attempt_pass": sum(i["passed"] for i in items),
        "gallery_pass_first_known": len(gallery),
        "gallery_pass_first_failed": sum(i["first"] == "fail" for i in gallery),
        "overlap_builds": sum(i["early_overlap"] > 0 for i in items),
        "overlap_files": sum(i["early_overlap"] for i in items),
    }


def rate_intervals(items):
    groups = grouped(items, lambda r: r["bench"])
    draws = defaultdict(list)
    for sample in resample(sorted(groups)):
        block = [r for g in sample for r in groups[g]]
        m = counts(block)
        for name, num, denom in (
            ("first", "first_pass", "first_known"),
            ("any", "any_pass", "builds"),
            ("all", "all_pass", "builds"),
            ("per_try", "attempt_pass", "labelled"),
            (
                "initial_failure_given_gallery_success",
                "gallery_pass_first_failed",
                "gallery_pass_first_known",
            ),
        ):
            draws[name].append(m[num] / m[denom] if m[denom] else None)
        draws["any_minus_first"].append((m["any_pass"] - m["first_pass"]) / m["builds"])
    return intervals(draws)


def assess(index, takes=None):
    require(freeze_inputs() == read(STUDY / "freeze.json"), "study changed")
    initial, redesigns, rejected = joined(index)
    accepted = {r["id"]: r for r in records().values() if r["split"] == "reserved"}
    chosen = {k: v for k, v in initial.items() if v["split"] == "reserved"}
    require(all(v["n"] == v["labelled"] for v in chosen.values()), "unknown trial labels")
    require(all(v["first"] is not None for v in chosen.values()), "missing first observations")
    gallery_rows, _ = dataset("reserved")
    signals = load_signals("reserved", gallery_rows)
    original = {r["id"]: r for r in gallery_rows}
    model = load_model()
    analyses = {}
    for name, include in (
        ("all", lambda r: True),
        ("no_early_overlap", lambda r: not r["early_overlap"]),
        ("byte_exact", lambda r: r["match"] == "byte"),
        ("strict", lambda r: not r["early_overlap"] and r["match"] == "byte"),
    ):
        eligible = {k: v for k, v in chosen.items() if include(v)}
        sample = list(eligible.values())
        rows = [
            {**accepted[k], "crossed": r["first"] == "pass", "mode": "no_cross"}
            for k, r in sorted(eligible.items())
        ]
        missing = [{**r, "reason": "no eligible try zero"} for k, r in accepted.items() if k not in eligible]
        pred = predictions(rows, missing, model)
        analysis = {
            "ids": sorted(eligible),
            "total": counts(sample),
            "intervals": rate_intervals(sample),
            "obstacles": {b: counts(group) for b, group in grouped(sample, lambda r: r["bench"]).items()},
            "prediction": {k: pred[k] for k in ("summary", "cluster_intervals", "success_bounds")},
        }
        if takes is not None:
            by_path = {
                r["path"]: r for r in index["trials"] if r["use"] == "benchmark" and r["recorded_try"] == 0
            }
            available, view = [], {}
            for r in rows:
                k = r["id"]
                attempt = by_path[eligible[k]["path"]]
                t = takes.get(attempt["id"])
                if t is None or "real" not in t:
                    continue
                require(
                    t["clip"] == attempt["clip"]
                    and t["build"] == index["designs"][attempt["path"]]["design_sha256"],
                    "different footage or design",
                )
                require(
                    k in original and original[k]["design_sha256"] == r["design_sha256"],
                    "no matching simulated footage",
                )
                # Reuse only the identical submission's simulation. The physical video
                # is the raw take at index zero, even for a gallery success after failure.
                sim = original[k]["sim_sha256"]
                available.append({**r, "sim_sha256": sim, "real_sha256": t["clip"]})
                view[k] = {**t, "pair": digest([sim, t["clip"]])}
            require(available and set(view) <= original.keys(), "no paired gallery menu")
            analysis["video_exclusions"] = sorted(set(eligible) - view.keys())
            for endpoint, data, media in (
                ("try_zero", available, view),
                ("gallery", [original[r["id"]] for r in available], signals),
            ):
                results = replay(data, media, model)
                analysis[endpoint] = {
                    k: results[k]
                    for k in ("summary", "intervals", "excluded_by_rules", "menu_sizes", "episodes")
                }
        analyses[name] = analysis
    return {
        "projection": digest(index),
        "takes": digest(takes) if takes is not None else None,
        "cohorts": dict(Counter(r["use"] for r in index["trials"])),
        "video_rows": sum(bool(r["clip"]) for r in index["trials"]),
        "unique_clips": len({r["clip"] for r in index["trials"] if r["clip"]}),
        "initial": initial,
        "redesigns": redesigns,
        "quarantine": rejected,
        "reserved": analyses,
        "unobserved": sorted(set(accepted) - chosen.keys()),
        "disagreement": sorted(
            k for k, v in initial.items() if v["gallery"] is not None and v["gallery"] != v["any_pass"]
        ),
    }


def observations():
    rows = read(TRIALS / "takes.json")
    require(
        digest(rows) == "9bb27b0c2b331e469b8dc8825419543e6bb69ab0ddf29131a3a2f87a57b9d0ef",
        "unverified first-take evidence",
    )
    return rows


def rope_lineage():
    from .videos import ROPE
    from .io import ROOT, sha

    index = source()
    takes = observations()
    initial, redesigns, _ = joined(index)
    base = initial[ROPE]
    result = {"revision": read(TRIALS / "source.json")["revision"]}
    matches = [p for p, v in redesigns.items() if v["original"] == ROPE]
    require(len(matches) == 1, "missing or ambiguous rope redesign")
    for name, path in [("original", base["path"]), ("redesign", matches[0])]:
        design = index["designs"][path]
        runs = []
        group = [x for x in index["trials"] if x.get("path") == path]
        for r in sorted(group, key=lambda x: x["recorded_try"]):
            motion = takes[r["id"]]
            require(
                motion["clip"] == r["clip"] and motion["build"] == design["design_sha256"],
                "wrong raw footage for rope replay",
            )
            runs.append(
                {
                    "try": r["recorded_try"],
                    "id": r["id"],
                    "crossed": {"pass": True, "fail": False, None: None}[r["label"]],
                    "video_sha256": r["clip"],
                    "motion": motion["real"],
                }
            )
        result[name] = {
            **{
                k: design[k]
                for k in ("design_sha256", "sim_id", "mass_g", "cross_time_s", "loops", "n_pieces")
            },
            "file": path,
            "trials": runs,
        }
    r = read(TRIALS / "retake.json")
    judge = r["verdict"]
    require(
        judge["sha256"] == result["redesign"]["design_sha256"]
        and judge["course"] == "rope_L1"
        and judge["historical"] is None
        and judge["mujoco"] == "3.12.0"
        and judge["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"),
        "redesign simulation provenance mismatch",
    )
    if judge["passed"]:
        require(
            judge["plain"]["passed"]
            and not judge["review_critical"]
            and judge["validate"]["ok"]
            and {v["nudge"] for v in judge["nudges"] if v["passed"] and not v["error"]}
            == {"offset_1mm", "commands_50ms_late"},
            "unverified retest simulation",
        )
    result.update(
        changes=redesigns[matches[0]]["changed"],
        current_judge={
            "run": r["run"],
            "passed": judge["passed"],
            "plain_s": judge["plain"]["time_s"],
            "nudges": judge["nudges"],
        },
    )
    return result
