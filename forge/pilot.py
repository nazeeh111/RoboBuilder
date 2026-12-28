"""Randomize a matched bench pilot and audit a manually collected ledger.

No device I/O. This tool does not grant bench authorization. Registration
records the protocol. Operator identity and fidelity require independent checks.
"""

from __future__ import annotations

import argparse
import math
import re
from collections import defaultdict
from pathlib import Path
from random import Random

from .coder import ARGS, MODEL, VERSION
from .evaluate import grouped, intervals, proportion, resample
from .io import ROOT, STUDY, digest, read, require, save, sha
from .loop import _check_trial
from .package import verify

ARMS = ("upstream", "direct", "guard_no_assay", "agreement")
LIMITS = {"attempts": 2, "measurements": 1, "proposals": 4, "context": 768, "generation": 96}
SOURCES = ("pilot.py", "loop.py", "coder.py", "rescue.py", "agreement.py", "package.py")
CONDITIONS = {"id", "family", "condition"}


def name(value):
    return isinstance(value, str) and bool(re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value))


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def inspect_kit(path, bank):
    m = verify(path)
    require(
        m["task"] == "ramp_L1"
        and m["dry_only"] is False
        and not m["print_required"]
        and bank["controls"].get(m["variant"]) == m["design_sha256"],
        "pilot requires a reviewed stock ramp program in the decision bank",
    )
    parts = read(path / "design.json")
    return {
        "variant": m["variant"],
        "design": m["design_sha256"],
        "stock": m["stock_sha256"],
        "course": m["files"]["course.json"],
        "program": m["files"]["program.json"],
        "assembly": digest(
            {
                k: v
                for k, v in parts.items()
                if k not in ("motor_program", "name", "description", "start_gap_mm")
            }
        ),
    }


def allocate(config, first):
    require(
        set(config)
        == {
            "seed",
            "setups",
            "development_families",
            "currency",
            "cost_limit",
            "labor_minutes_limit",
            "example",
        },
        "incomplete plan or unexpected field",
    )
    require(
        type(config["example"]) is bool and type(config["seed"]) is int, "check the example flag and seed"
    )
    require(re.fullmatch("[A-Z]{3}", config["currency"]), "use a three-letter currency")
    for k in ("cost_limit", "labor_minutes_limit"):
        require(number(config[k]) and config[k] > 0, "missing budget")
    setups = config["setups"]
    seen = config["development_families"]
    require(isinstance(seen, list) and all(name(f) for f in seen), "development family names")
    require(isinstance(setups, list) and setups, "missing independent setups")
    require(
        all(
            set(s) == CONDITIONS
            and name(s["id"])
            and name(s["family"])
            and isinstance(s["condition"], str)
            and s["condition"].strip()
            for s in setups
        ),
        "invalid setup",
    )
    require(len({s["id"] for s in setups}) == len(setups), "duplicate setup")
    require(not {s["family"] for s in setups}.intersection(seen), "development family in evaluation")
    rng = Random(config["seed"])
    slots = []
    for setup in setups:
        order = list(ARMS)
        rng.shuffle(order)
        seed = rng.randrange(1, 2**30)
        for ordinal, arm in enumerate(order, 1):
            code = f"{rng.getrandbits(48):012x}"
            slots.append(
                {
                    "code": code,
                    "setup": setup["id"],
                    "family": setup["family"],
                    "position": ordinal,
                    "seed": seed,
                    "arm": arm,
                }
            )
    require(len({s["code"] for s in slots}) == len(slots), "assignment collision")
    return {
        "schema": 1,
        "config": config,
        "slots": slots,
        "initial": first,
        "actor": {"model_sha256": MODEL, "llama_release": VERSION, "arguments": ARGS},
        "limits": LIMITS,
        "sources": {k: sha(ROOT / "forge" / k) for k in SOURCES},
        "banks": {k: sha(STUDY / k) for k in ("decision-bank.json", "agreement/fit.json")},
    }


def register(start, config, out):
    require(not out.exists(), "refusing to replace a registration")
    first = inspect_kit(start, read(STUDY / "decision-bank.json"))
    plan = allocate(config, first)
    # Use opaque names on observer sheets. The registration is for the coordinator only.
    out.mkdir(parents=True, exist_ok=False)
    save(out / "protocol.json", plan)
    save(out / "returns.json", {s["code"]: None for s in plan["slots"]})
    save(
        out / "observer.json",
        {s["code"]: [None, None] for s in sorted(plan["slots"], key=lambda s: s["code"])},
    )
    return digest(plan)


def within(folder, relative):
    require(
        isinstance(relative, str) and relative and not Path(relative).is_absolute(), "relative input required"
    )
    path = folder / relative
    require(
        path.resolve().is_relative_to(folder.resolve()) and not path.is_symlink(),
        "input is outside the pilot directory",
    )
    return path


def validate_calls(slot, row, designs):
    calls = row["calls"]
    require(row["model_sha256"] == MODEL and row["seed"] == slot["seed"], "actor or seed changed")
    require(isinstance(calls, list) and len(calls) < LIMITS["proposals"], "the common proposal uses slot one")
    checked = set()
    for call in calls:
        require(set(call) == {"prompt_tokens", "generated_tokens", "design_sha256"}, "invalid call receipt")
        generated = call["generated_tokens"]
        prompt = call["prompt_tokens"]
        require(
            type(generated) is int
            and type(prompt) is int
            and 0 < generated <= LIMITS["generation"]
            and prompt > 0
            and prompt + generated <= LIMITS["context"],
            "token cap",
        )
        candidate = call["design_sha256"]
        require(candidate is None or re.fullmatch("[0-9a-f]{64}", candidate), "proposal digest")
        checked.add(candidate)
    require(set(designs[1:]) <= checked, "unlogged follow-up proposal")


def audit_return(folder, plan, slot, row, bank, registry):
    require(
        set(row)
        == {
            "reviewed",
            "model_sha256",
            "seed",
            "calls",
            "measurement",
            "minutes",
            "cost",
            "events",
            "reason",
        },
        "unexpected return fields",
    )
    require(
        row["reviewed"] is True and isinstance(row["reason"], str) and row["reason"].strip(),
        "review the return",
    )
    require(number(row["cost"]) and number(row["minutes"]), "invalid resource record")
    events = row["events"]
    require(isinstance(events, list) and len(events) <= LIMITS["attempts"], "attempt cap")
    measured = row["measurement"]
    require(
        measured is None or (slot["arm"] == "agreement" and measured in ("grip", "motor_scale")),
        "unexpected reading",
    )
    first = plan["initial"]
    builds, designs, records = {}, [], []
    for i, e in enumerate(events):
        require(
            set(e) == {"kind", "kit", "chassis", "record", "clip", "contained"} and name(e["chassis"]),
            "event fields",
        )
        kit = within(folder, e["kit"])
        info = inspect_kit(kit, bank)
        require(
            info["stock"] == first["stock"] and info["course"] == first["course"], "course or stock changed"
        )
        if i == 0:
            require(info == first, "different starting program")
        else:
            require(records[0]["task"] is False, "only retry after an adjudicated task failure")
            if records[0]["kind"] == "assembly_failed":
                require(e["chassis"] != events[0]["chassis"], "a failed assembly cannot be reused")
        designs.append(info["design"])
        chassis = e["chassis"]
        require(
            registry["builds"].setdefault(chassis, slot["code"]) == slot["code"],
            "chassis reused between arms",
        )
        require(
            builds.setdefault(chassis, info["assembly"]) == info["assembly"],
            "same chassis ID on different hardware",
        )
        if e["kind"] in ("assembly_failed", "lost"):
            require(
                all(e[k] is None for k in ("record", "clip", "contained")), "non-recorded event has verdict"
            )
            require(
                not (i and e["kind"] == "assembly_failed" and chassis == events[0]["chassis"]),
                "a failed new assembly needs a new ID",
            )
            records.append(
                {
                    "task": None if e["kind"] == "lost" else False,
                    "crossed": None,
                    "launched": e["kind"] == "lost",
                    "kind": e["kind"],
                }
            )
            continue
        require(e["kind"] == "trial", "unknown event")
        r = read(within(folder, e["record"]))
        _check_trial(kit, within(folder, e["clip"]), r)
        require(
            r["new_capture"] is True and r["operator_reviewed"] is True, "original reviewed capture required"
        )
        for key in ("trial_id", "clip_sha256"):
            require(r[key] not in registry[key], "reused trial or clip")
            registry[key].add(r[key])
        for field in ("motor_scale", "grip"):
            if r[field] is not None:
                require(i == 0 and measured == field, "unmetered reading")
        status = r["result"]
        stop = e["contained"]
        require(stop is None or type(stop) is bool, "invalid containment label")
        require(
            (status == "unknown" and stop is None)
            or (status == "fail" and stop is False)
            or status == "pass",
            "containment is separate from crossing",
        )
        records.append(
            {
                "kind": "trial",
                "crossed": None if status == "unknown" else status == "pass",
                "task": stop if status == "pass" else (None if status == "unknown" else False),
                "launched": True,
                "trial": r["trial_id"],
                "clip": r["clip_sha256"],
            }
        )
    if measured is not None:
        require(
            records and records[0]["kind"] == "trial" and records[0]["crossed"] is False,
            "reading without an observed failure",
        )
    validate_calls(slot, row, designs)
    passed = any(x["task"] is True for x in records)
    unknown = not passed and any(x["task"] is None for x in records)
    deviations = [
        k
        for k, amount, limit in [
            ("cost", row["cost"], plan["config"]["cost_limit"]),
            ("labor", row["minutes"], plan["config"]["labor_minutes_limit"]),
        ]
        if amount > limit
    ]
    return {
        **slot,
        "pending": False,
        "success": int(passed),
        "unknown": int(unknown),
        "crossed": int(any(r["crossed"] for r in records)),
        "attempts": sum(x["launched"] for x in records),
        "false_passes": sum(x["launched"] and x["task"] is False for x in records),
        "scored": sum(x["launched"] and x["task"] is not None for x in records),
        "failed_assemblies": sum(r["kind"] == "assembly_failed" for r in records),
        "chassis": len(builds),
        "wasted": len(builds) - int(passed),
        "measurements": int(measured is not None),
        "generated_tokens": sum(c["generated_tokens"] for c in row["calls"]),
        "prompt_tokens": sum(c["prompt_tokens"] for c in row["calls"]),
        "proposals": 1 + len(row["calls"]),
        "minutes": row["minutes"],
        "cost": row["cost"],
        "deviations": deviations,
        "records": records,
        "programs": designs,
        "receipt_sha256": digest(row),
    }


def summary(rows):
    finished = [r for r in rows if not r["pending"]]

    def count(k):
        return sum(r[k] for r in finished)

    n = len(rows)
    solved = count("success")
    unscored = count("unknown")
    pending = n - len(finished)
    measured = {
        k: count(k)
        for k in (
            "attempts",
            "chassis",
            "failed_assemblies",
            "false_passes",
            "scored",
            "cost",
            "minutes",
            "proposals",
            "prompt_tokens",
            "generated_tokens",
            "measurements",
            "crossed",
        )
    }
    return {
        "assigned": n,
        "pending": pending,
        "unscored": unscored,
        "successes": solved,
        "success_share_bounds": [solved / n, (solved + unscored + pending) / n],
        "unsuccessful_chassis_bounds_returned": [count("wasted") - unscored, count("wasted")],
        "false_pass_rate_scored": proportion(count("false_passes"), count("scored")),
        "false_pass_share_bounds_launched": [
            proportion(count("false_passes"), count("attempts")),
            proportion(count("false_passes") + count("attempts") - count("scored"), count("attempts")),
        ],
        "tests_per_confirmed_success": proportion(count("attempts"), solved),
        "cost_per_confirmed_success": proportion(count("cost"), solved),
        **measured,
    }


def analyze(rows):
    arms = grouped(rows, lambda r: r["arm"])
    result = {
        "summary": {k: summary(v) for k, v in arms.items()},
        "budget_exceptions": [r["code"] for r in rows if not r["pending"] and r["deviations"]],
        "comparisons": None,
        "assignments": rows,
    }
    paired = result["summary"]
    low, high = paired["agreement"]["success_share_bounds"]
    result["success_difference_bounds"] = {
        f"agreement_minus_{k}": [
            low - paired[k]["success_share_bounds"][1],
            high - paired[k]["success_share_bounds"][0],
        ]
        for k in ARMS[:-1]
    }
    if result["budget_exceptions"] or any(r["pending"] or r["unknown"] for r in rows):
        return result
    groups = grouped(rows, lambda r: r["family"])
    if len(groups) < 2:
        return result
    draws = defaultdict(list)

    def contrast(sample):
        blocks = grouped([r for k in sample for r in groups[k]], lambda r: r["arm"])
        for k in ARMS[:-1]:
            for f in ("success", "wasted", "attempts", "minutes", "cost"):
                diff = sum(r[f] for r in blocks["agreement"]) - sum(r[f] for r in blocks[k])
                yield f"agreement_minus_{k}/{f}", diff / len(blocks[k])

    for sample in resample(sorted(groups)):
        for key, value in contrast(sample):
            draws[key].append(value)
    result["comparisons"] = intervals(draws)
    for key, estimate in contrast(sorted(groups)):
        result["comparisons"][key]["estimate"] = estimate
    return result


def audit(folder, fingerprint):
    plan = read(folder / "protocol.json")
    require(
        digest(plan) == fingerprint and plan == allocate(plan["config"], plan["initial"]),
        "registration drift",
    )
    submissions = read(folder / "returns.json")
    observer = read(folder / "observer.json")
    require(observer.keys() == submissions.keys(), "missing observer rows")
    require(set(submissions) == {s["code"] for s in plan["slots"]}, "dropped or extra assignment")
    bank = read(STUDY / "decision-bank.json")
    registry = {"builds": {}, "clip_sha256": set(), "trial_id": set()}
    rows = []
    for slot in plan["slots"]:
        answer = submissions[slot["code"]]
        if answer is None:
            require(observer[slot["code"]] == [None, None], "unaccounted observer result")
            rows.append({**slot, "pending": True})
            continue
        require(plan["config"]["example"] is False, "example registration cannot receive outcomes")
        episode = audit_return(folder, plan, slot, answer, bank, registry)
        grades = [None, None]
        for index, event in enumerate(episode["records"]):
            if event["kind"] == "trial":
                grades[index] = {
                    "clip_sha256": event["clip"],
                    "crossing": event["crossed"],
                    "contained": event["task"],
                }
        require(digest(grades) == digest(observer[slot["code"]]), "observer label or clip mismatch")
        rows.append(episode)
    return {
        "protocol": fingerprint,
        "currency": plan["config"]["currency"],
        "submission_sha256": digest(submissions),
        "observer_sha256": digest(observer),
        "example": plan["config"]["example"],
        "status": "Operator-reported pilot. No device connection or independent verification of assignment fidelity.",
        **analyze(rows),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(required=True, dest="command")
    reg = commands.add_parser("register")
    reg.add_argument("start", type=Path)
    reg.add_argument("config", type=Path)
    reg.add_argument("--out", type=Path, required=True)
    check = commands.add_parser("audit")
    check.add_argument("folder", type=Path)
    check.add_argument("--fingerprint", required=True)
    check.add_argument("--out", type=Path, required=True)
    a = cli.parse_args()
    if a.command == "register":
        print(register(a.start, read(a.config), a.out))
    else:
        require(not a.out.exists(), "do not overwrite an earlier analysis")
        report = audit(a.folder, a.fingerprint)
        save(a.out, report)
        print(
            (
                "Incomplete or outside comparison criteria"
                if report["comparisons"] is None
                else "Complete matched pilot"
            ),
            a.out,
        )
