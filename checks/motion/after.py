"""Bind each subsequent experiment to its Git history, re-score inputs and compare released tables."""

from __future__ import annotations

import subprocess
from functools import cache
from itertools import pairwise
from pathlib import Path

from checks.motion import (
    approach_films,
    approach_report,
    approach_test,
    beam_test,
    cause_limit_report,
    cause_observe,
    cause_probe,
    cause_report,
    clock_report,
    commission_bank,
    commission_challenge,
    early,
    locate_report,
    locate_test,
    mount_test,
    passage_gate,
    passage_report,
    prefix,
    preload_films,
    preload_gate,
    preload_report,
    preload_test,
    return_report,
    return_test,
    rise_report,
    rise_test,
    slope_report,
    slope_test,
    tick,
    unused,
)
from forge.io import ROOT, read, require, sha
from forge.repair.chassis import HERE

PAIRS = (
    "clock-retro",
    "clock-retry",
    "return-sim",
    "return-gallery",
    "beam",
    "mount",
    "rise",
    "preload",
    "approach",
    "locate-sim",
    "locate-gallery",
)
TABLES = (
    "slope.csv",
    "tick-results.json",
    "commission-results.json",
    "commission.csv",
    "unused.csv",
    "unused-results.json",
    "prefix-results.json",
    "early-results.json",
    "slope.json",
    *(f"{name}{suffix}" for name in PAIRS for suffix in (".csv", "-results.json")),
)


def git(*command, data=None):
    return subprocess.check_output(["git", *command], cwd=ROOT, input=data).decode().splitlines()


def chronology():
    # Compare snapshots and current files with Git's native object IDs. Includes every
    # compressed 100 Hz path, without relying on GitHub, original local filenames or dates.
    history = git("rev-list", "--first-parent", "HEAD")
    order = {k: i for i, k in enumerate(history)}
    records = {}
    checked = {}

    @cache
    def full(prefix):
        matches = [h for h in history if h.startswith(prefix)]
        require(len(matches) == 1, "use a full clone including " + prefix)
        return matches[0]

    @cache
    def files(prefix):
        rows = git(
            "ls-tree",
            "-r",
            full(prefix),
            "--",
            "checks",
            "examples",
            "forge",
            "robobuilder",
            "study",
            "reference_results/designs/sonnet-5.5/rope_L1/cross.json",
        )
        return {line.split("\t")[1]: line.split()[2] for line in rows if line.startswith("100")}

    def same(rev, paths, before=None):
        for path in paths:
            require(path in files(rev), f"{path} was missing from {rev}")
            if before:
                require(path not in files(before), f"{path} was already present at {before}")
            require(
                checked.setdefault(path, files(rev)[path]) == files(rev)[path],
                "edited experiment file " + path,
            )

    def deposit(rev, prior, *names):
        same(rev, ["study/motion/" + k for k in names], prior)

    def sequence(name, plan, policy, first, last, paths):
        chain = [full(x) for x in (plan, policy, first, last)]
        require(all(order[x] > order[y] for x, y in pairwise(chain)), "incorrect order " + name)
        records[name] = chain
        same(plan, ["study/motion/" + name.upper() + "_PLAN.md"])
        same(policy, paths)
        if name in ("return", "locate"):
            deposit(first, policy, name + "-annotations.json")
            deposit(last, first, name + "-sim.json", name + "-gallery.json")
        else:
            deposit(first, policy, name + "-first.json")
            deposit(last, first, name + "-retry.json")
        if name in ("beam", "mount", "rise", "preload", "approach"):
            poses = "wheel-centres" if name == "beam" else name + "-centres"
            for prefix, rev, previous in [("first", first, policy), ("retry", last, first)]:
                paths = [n for n in files(rev) if n.startswith("study/motion/" + poses + "/" + prefix + "-")]
                require(len(paths) == (6 if prefix == "first" else 12), "incomplete support traces")
                same(rev, paths, previous)

    slope = list(slope_test.lock()["files"])
    sequence("slope", "f203493", "648e062", "d9b61ba", "e0f4dd3", slope)
    deposit("648e062", "f203493", "slope-gate.json")
    sequence("clock", "2b264fe", "76af452", "377e4cf", "9024acf", [*slope, "checks/motion/clock_test.py"])
    deposit("76af452", "2b264fe", "clock-retro-options.json")
    deposit("9024acf", "76af452", "clock-retro.json")
    sequence("return", "9c1ca6d", "f8b4a3a", "545c535", "3f2a038", return_test.lock())
    sequence("beam", "803cb5e", "42d27ee", "822b25d", "baf6558", beam_test.SOURCES)
    deposit("8ec71bc", "42d27ee", "beam-annotations.json")
    deposit("bc7edde", "8ec71bc", "beam-gallery.json")
    sequence("mount", "bc7edde", "f1340c9", "9983612", "999a7e5", [*beam_test.SOURCES, *mount_test.SOURCES])
    deposit("f9f9317", "9983612", "mount-reference.json", "mount-centres/reference-other.json")
    same("1a41411", ["checks/motion/mount_reference.py"])
    same("d54f95e", ["study/motion/WHEEL_HEIGHT.md", "checks/motion/height.py"])
    require(
        order[full("f9f9317")] > order[full("d54f95e")] > order[full("999a7e5")],
        "incorrect height chronology",
    )
    sequence(
        "rise",
        "564c02e",
        "94b1fe5",
        "f1e7ed9",
        "ca55c4d",
        [*mount_test.SOURCES, *beam_test.SOURCES, *rise_test.freeze()["sources"]],
    )
    deposit(
        "999a7e5",
        "baf6558",
        "passage-films.json",
        *["passage-" + n + "-SIM.mp4" for n in ("launch", "miss", "stale", "watch")],
    )
    deposit("6b2a420", "a819dad", "passage-gate.json")
    same("a819dad", ["checks/motion/passage_gate.py"])
    sequence("preload", "ba9cf3b", "050fac9", "79b9036", "780bd94", preload_test.FILES)
    deposit("050fac9", "ba9cf3b", "preload-gate.json")
    deposit(
        "8e95402", "780bd94", "preload-films.json", *[n + "-SIM.mp4" for n, k, arm in preload_films.tasks()]
    )
    for old, start, last, stem, study in (
        ("780bd94", "b9fa4c2", "5712e5c", "unused", "UNUSED_PLAN.md"),
        ("5712e5c", "a1c2a2a", "b173202", "prefix", "PREFIX_PLAN.md"),
        ("b173202", "f8be5dd", "1cef2a6", "early", "EARLY_PLAN.md"),
    ):
        require(order[full(old)] > order[full(start)] > order[full(last)], "unexpected diagnostic chronology")
        same(start, ["checks/motion/" + stem + ".py", "study/motion/" + study])
        deposit(last, start, stem + ".json", stem + "-results.json")
        records[stem] = [full(start), full(last)]
    deposit(
        "5712e5c",
        "b9fa4c2",
        "unused.csv",
        *["unused-centres/" + str(a) + ".json" for a in preload_test.ANGLES],
    )
    plan, screen, challenge = "3252932", "4f885e0", "82a23d6"
    require(order[full(plan)] > order[full(screen)] > order[full(challenge)], "incorrect commissioning order")
    same(plan, commission_bank.SOURCES)
    deposit(
        screen,
        plan,
        "commission-screen.json",
        "commission-choices.json",
        *[f"commission-centres/screen-{a}.json" for a in commission_bank.ANGLES],
    )
    deposit(
        challenge,
        screen,
        "commission-challenge.json",
        "commission-results.json",
        "commission.csv",
        *[f"commission-centres/challenge-{a}.json" for a in commission_bank.ANGLES],
    )
    records["commission"] = [full(ref) for ref in (plan, screen, challenge)]
    sequence("locate", "e077d11", "4d66df1", "b8e0b96", "2f9e937", locate_test.SOURCES)
    sequence("approach", "10c129d", "89e16b9", "02aad70", "73978b9", approach_test.SOURCES)
    deposit("89e16b9", "10c129d", "approach-gate.json")
    same("89e16b9", ["checks/motion/approach_report.py"])
    same("10c129d", ["forge/repair/approach.py", "checks/motion/approach_gate.py"])
    revisions = [full(r) for r in ("73978b9", "a42fac3", "5e6509b", "753a99d")]
    require(all(order[a] > order[b] for a, b in pairwise(revisions)), "incorrect diagnostic order")
    records["tick"] = revisions
    same("a42fac3", ["checks/motion/approach_films.py"])
    same("5e6509b", tick.FILES)
    deposit(
        "753a99d",
        "5e6509b",
        "tick.json",
        "tick-results.json",
        "tick-centres/V88.json",
        "tick-centres/V96.json",
        "approach-films.json",
        *[n + "-SIM.mp4" for n in approach_films.TASKS],
    )
    # The original-only selector, two video readers and simulation inputs predate
    # the separate comparison. Pin the raw rows, not a hash of the derived plot.
    chain = (
        "3c902b2",
        "27eb5ec",
        "f57f54b",
        "eb8087c",
        "dfae229",
        "ef840b8",
        "34b7d73",
        "d73cea1",
        "f6ac332",
        "b18aeee",
    )
    records["cause"] = [full(x) for x in chain]
    require(all(order[a] > order[b] for a, b in pairwise(records["cause"])), "incorrect nomination order")
    same("3c902b2", ["study/cause/PLAN.md", "forge/cause.py"])
    same("27eb5ec", cause_probe.SOURCES)
    same("f57f54b", cause_observe.READERS)
    same("f57f54b", ["study/cause/launch.json"], "27eb5ec")
    same(
        "eb8087c",
        [
            "checks/motion/cause_select.py",
            "study/cause/rope-grid.json",
            "study/cause/nomination.json",
            "study/cause/separate-inputs.json",
        ],
        "f57f54b",
    )
    same("ef840b8", ["checks/motion/cause_recover.py"])
    same("34b7d73", ["checks/motion/cause_long.py", "study/cause/LIMITS.md"], "ef840b8")
    same(
        "d73cea1",
        [
            "study/cause/reruns.json",
            "study/cause/separate.json",
            "study/cause/results.json",
            "study/cause/designs.csv",
        ],
        "34b7d73",
    )
    same("f6ac332", ["checks/motion/cause_limit_report.py"], "d73cea1")
    same("b18aeee", ["study/cause/long.json", "study/cause/sensitivity.json"], "f6ac332")
    names = sorted(checked)
    require(all((ROOT / n).is_file() and not (ROOT / n).is_symlink() for n in names), "missing evidence")
    actual = git("hash-object", "--stdin-paths", data=("\n".join(names) + "\n").encode())
    for name, h in zip(names, actual, strict=True):
        require(checked[name] == h, "changed after deposit · " + name)
    print("VERIFIED RESERVATIONS", len(records), len(names), "locked files", flush=True)
    return {"revisions": records, "covered": len(names)}


def recreate(out: Path, history_check=True):
    out.mkdir(parents=True, exist_ok=True)
    result = chronology() if history_check else {}
    slope_report.run(out)
    for stage in ("clock-retro", "clock-retry"):
        clock_report.report(stage, out)
    for physical in (False, True):
        return_report.report(out, physical)
    for study in ("beam", "mount"):
        passage_report.run(out, study)
    rise_report.report(out)
    passage_gate.verify(read(passage_gate.GATE))
    preload_gate.verify(read(preload_gate.GATE))
    preload_report.report(out)
    preload_films.check()
    unused.grade(out)
    prefix.inspect(read(prefix.LEDGER), out)
    early.check(read(early.EARLY), out)
    commission_challenge.report(out)
    for physical in (False, True):
        locate_report.report(out, physical)
    approach_report.report(out)
    tick.report(out)
    approach_films.check()
    for name in TABLES:
        require((out / name).read_bytes() == (HERE / name).read_bytes(), "different result · " + name)
    result["tables"] = {n: sha(out / n) for n in TABLES}
    cause_report.report(out / "cause")
    cause_limit_report.report(out / "cause")
    result["investigation"] = {
        p.name: sha(out / "cause" / p.name)
        for p in (cause_report.RESULTS, cause_report.DETAIL, cause_limit_report.SENSITIVITY)
    }
    print("VERIFIED REPLAYS", len(TABLES), "tables", flush=True)
    return result


if __name__ == "__main__":
    recreate(ROOT / "out" / "after")
