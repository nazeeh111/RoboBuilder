"""Replay the three-condition engineering screen. A screened choice never opens later challenge grades."""

from __future__ import annotations

import tempfile
from itertools import combinations
from pathlib import Path

from checks.motion.beam_record import deposit
from checks.motion.commission_bank import CHOICES, acquire, validate
from checks.motion.preload_gate import GATE, verify
from forge.io import ROOT, digest, encode, read, require, sha
from forge.repair.chassis import HERE
from forge.repair.commission import ANGLES, BANK, FRAMES, decide, task_plan

FOLDER = HERE / "commission-centres"
TASK = ROOT / "examples/landing.json"


def replay(folder=FOLDER, study=BANK):
    data = read(study)
    require(set(data) == set(map(str, ANGLES)), "wrong commissioning options")
    ids = verify(read(GATE), full=False)
    out = {}
    for x in ANGLES:
        path = folder / f"screen-{x}.json"
        entry = data[str(x)]
        require(entry["sha256"] == sha(path), "different commissioning evidence")
        out[str(x)] = validate(x, FRAMES, False, entry["data"], read(path), ids)
    return out


def ready(request, preflight, *, sim=False):
    if preflight.get("action"):
        return {}, {}
    extra = set(preflight["matches"]) - set(map(str, ANGLES))
    require(sim or not extra, "no exact drawing record. Use --simulate on Linux to test this drawing")
    if not sim:
        records = replay()
        return {s: records[s] for s in preflight["matches"]}, {}
    active = tuple(n for n, r in preflight["parts"].items() if r["fits"])
    cards = {}
    evidence = {}
    for option in preflight["matches"]:
        n = int(option)
        data, traces = acquire(n, active)
        cards[option] = validate(n, active, False, data, traces)
        evidence[option] = {"data": data, "traces": traces}
    return cards, evidence


def choices(observations):
    source = read(TASK)
    base = task_plan(source)
    chosen = {}
    for count in range(1, len(ANGLES) + 1):
        for group in combinations(map(str, ANGLES), count):
            match = {k: base["matches"][k] for k in group}
            q = {**base, "matches": match, "checks_needed": len(match) * 18}
            r = decide(source, q, observations)
            chosen["/".join(group)] = {
                k: r[k] for k in ("action", "measurement", "selected", "solutions", "why")
            }
    return {
        "screen_sha256": sha(BANK),
        "task_sha256": sha(TASK),
        "observations": digest(observations),
        "choices": chosen,
        "physical_pass": None,
    }


def lock_choices():
    data = choices(replay())
    deposit(CHOICES, encode(data) + b"\n")
    for k, v in data["choices"].items():
        print(k, v["action"], v["selected"], flush=True)
    print("SELECTED", sha(CHOICES))


def merge(folder):
    data = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for x in ANGLES:
            state = read(folder / f"commission-screen-{x}.json")
            path = folder / f"record-screen-{x}.json"
            data[str(x)] = {"data": state, "sha256": sha(path)}
            deposit(root / f"screen-{x}.json", path.read_bytes())
        deposit(root / BANK.name, encode(data) + b"\n")
        replay(root, root / BANK.name)
        for x in ANGLES:
            file = root / f"screen-{x}.json"
            deposit(FOLDER / file.name, file.read_bytes())
        deposit(BANK, (root / BANK.name).read_bytes())
    lock_choices()


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--merge", type=Path)
    o = p.parse_args()
    if o.merge:
        merge(o.merge)
    else:
        require(choices(replay()) == read(CHOICES), "changed selection")
