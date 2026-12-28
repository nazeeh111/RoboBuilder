"""Matched, closed-language retrieval with an identical coder and recorded trial zero."""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
from random import Random
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.matched import cases
from forge.coder import Generator, ARGS, MODEL, VERSION, grammar
from forge.evaluate import ARMS, DEFAULT_FEE, FIELDS, grouped, intervals, menus, resample, totals
from forge.evidence import SPLIT, REF
from forge.io import ROOT, STUDY, digest, read, require, save, sha
from forge.policy import correction, diagnose, load_model, probability, revise_distance

POLICIES = (*ARMS, "prior_only")
PROMPT = (
    "Emit one program to assemble and run a brick robot. Each run(letter) expands to the exact "
    "listed mechanical design, gearing and timed program. All options satisfied the original "
    "simulator and the same stock and fabrication rules. Choose one most likely to cross physically. "
    "Prefer fewer pieces on a tie. Output only the legal code."
)


class Coder(Generator):
    def complete(self, text, choices, seed):
        prompt = (
            f"<|im_start|>system\n{PROMPT}<|im_end|>\n<|im_start|>user\n{text} /no_think<|im_end|>\n"
            "<|im_start|>assistant\n<think>\n\n</think>\n\n"
        )
        syntax = grammar(choices)
        key = digest([prompt, syntax, seed, MODEL, VERSION, ARGS])
        if key not in self.cache:
            require(self.live, "missing recorded reply " + key)
            with tempfile.TemporaryDirectory() as temp:
                msg, rules = Path(temp) / "task", Path(temp) / "options.gbnf"
                msg.write_text(prompt)
                rules.write_text(syntax)
                start = time.monotonic()
                proc = subprocess.run(
                    [
                        self.exe,
                        "-m",
                        self.model,
                        *ARGS,
                        "--seed",
                        str(seed),
                        "--grammar-file",
                        str(rules),
                        "-f",
                        str(msg),
                    ],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=1200,
                )
                require(proc.returncode == 0, "local coding runtime failed: " + proc.stderr[-180:])
                answer = proc.stdout.strip().removesuffix("[end of text]").strip()

                def tokens(label):
                    m = re.search(
                        r"I common_perf_print:\s+" + label + r"\s*=\s*[\d.]+\s+ms\s*/\s*(\d+)", proc.stderr
                    )
                    require(m is not None, "missing runtime accounting")
                    return int(m[1])

                self.cache[key] = {
                    "source": answer,
                    "seed": seed,
                    "prompt_tokens": tokens("prompt eval time"),
                    "eval_runs": tokens("eval time"),
                    "wall_s": round(time.monotonic() - start, 3),
                }
                self.checkpoint(key)
        r = self.cache[key]
        require(
            r["seed"] == seed and 0 < r["prompt_tokens"] <= 672 and 0 < r["eval_runs"] <= 96, "resource cap"
        )
        return key, r["source"]


def describe(slate):
    first = next(iter(slate.values()))
    lines = [f"Cross {first['bench']} level {first['level']}. All candidates passed in simulation."]
    for code, r in slate.items():
        lines.append(
            f"{code} {r['pieces']} pieces, {r['mass_g']:.1f} g, {r['motors']} motors, "
            f"{r['gears']} gear meshes, {r['chains']} chains, {r['commands']} commands, "
            f"simulated crossing {r['sim_s']:.2f} s."
        )
    return "\n".join(lines)


def hint(policy, options, model, first, cue):
    ranked = {k: probability(model, v)["p"] for k, v in options.items()}
    action = "prior"
    if policy == "learned":
        advice = diagnose(model, [({**first, "crossed": False}, cue)], measurement_cost=DEFAULT_FEE)
        action = advice["action"]
        if action == "measure":
            return action, None
        if action == "correct":
            ranked = {k: correction(p, advice) for k, p in ranked.items()}
            if max(ranked.values()) < 0.5:
                return "withhold", None
        else:
            ranked = {k: p + 0.05 * revise_distance(first, options[k], cue) for k, p in ranked.items()}
    return action, max(ranked, key=ranked.get)


def episode(arm, slate, seed, coder, model, motion, truth):
    remaining = dict(slate)
    attempts, calls, actions = [], [], []
    singleton = measurements = 0
    recommended = None
    price = 0.0
    success = False
    feedback = ""
    for turn in range(2):
        singleton += int(len(remaining) == 1)
        key, program = coder.complete(describe(remaining) + feedback, remaining, seed + 101 * turn)
        calls.append(key)
        if program not in remaining:
            actions.append("invalid")
            break
        build = remaining.pop(program)
        identity = build["id"]
        require(sha(REF / build["path"]) == build["design_sha256"], "call target drift")
        # Only the selected program receives its archived trial outcome.
        attempts.append(identity)
        price += 1 + build["pieces"] / 200 + 0.5 * build["printed"]
        success = truth[identity]
        if success or not remaining or turn == 1:
            break
        feedback = (
            f"\nPrevious {program} passed simulation but failed physically. Choose a different program."
        )
        if arm != "upstream":
            cue = motion[identity]
            obs = cue["real"]
            feedback += (
                f" Its real video at 8 Hz had {obs['frames']} frames. "
                f"Active frame fraction {obs['active_fraction']}, horizontal motion span "
                f"{obs['motion_span']} of view. Quality flags {len(obs['flags'])}."
            )
            if arm in ("learned", "prior_only"):
                action, pick = hint(arm, remaining, model, build, cue)
                actions.append(action)
                if action == "measure":
                    measurements = 1
                    price += DEFAULT_FEE
                if not pick:
                    break
                recommended = remaining[pick]["id"]
                feedback += f" The estimator recommends {pick}."
    row = next(iter(slate.values()))
    require(len(calls) + measurements <= 2 and price <= 7, "attempt budget")
    return {
        "bench": row["bench"],
        "level": row["level"],
        "arm": arm,
        "seed": seed,
        "menu": [r["id"] for r in slate.values()],
        "tries": attempts,
        "actions": actions,
        "requests": measurements,
        "success": success,
        "experiments": len(attempts),
        "waste": len(attempts) - int(success),
        "cost": round(price, 6),
        "model_calls": calls,
        "singleton": singleton,
        "hint": recommended,
    }


def compare(label, actor, *, omit=()):
    model = load_model()
    visible, camera, truth = cases(label, "try_zero")
    tasks, excluded = menus([r for r in visible if r['id'] not in omit])
    require(len(tasks) == 8, "missing task")
    episodes = []
    for task, menu in sorted(tasks.items()):
        for seed in SPLIT["seeds"]:
            ordered = list(menu)
            Random(seed).shuffle(ordered)
            slate = {f"run({chr(65 + i)})": row for i, row in enumerate(ordered)}
            group = [episode(arm, slate, seed, actor, model, camera, truth) for arm in POLICIES]
            require(
                len({r["model_calls"][0] for r in group}) == 1
                and len({tuple(r["tries"][:1]) for r in group}) == 1,
                "different first call",
            )
            episodes.extend(group)
    arms = grouped(episodes, lambda e: e["arm"])
    stats = {}
    for arm, rows in arms.items():
        calls = [actor.cache[k] for x in rows for k in x["model_calls"]]
        stats[arm] = {
            **totals(rows),
            "inferences": len(calls),
            "prompt_tokens": sum(v["prompt_tokens"] for v in calls),
            "evaluation_runs": sum(v["eval_runs"] for v in calls),
            "logical_inference_s": round(sum(v["wall_s"] for v in calls), 3),
            "invalid": sum("invalid" in r["actions"] for r in rows),
            "singleton": sum(r["singleton"] for r in rows),
            "hints": sum(bool(r["hint"]) for r in rows),
            "followed": sum(bool(r["hint"] and r["tries"][-1] == r["hint"]) for r in rows),
        }
    clusters = {k: grouped(v, lambda r: r["bench"]) for k, v in arms.items()}
    draws = defaultdict(list)
    for groups in resample(sorted(clusters["learned"])):
        values = {k: totals([e for g in groups for e in rows[g]]) for k, rows in clusters.items()}
        for other in ("direct", "upstream", "prior_only"):
            for metric in FIELDS:
                a, b = values["learned"][metric], values[other][metric]
                draws[f"learned_minus_{other}/{metric}"].append(a - b if None not in (a, b) else None)
    return {
        "summary": stats,
        "episodes": episodes,
        "intervals": intervals(draws),
        "excluded_by_rules": excluded,
    }


def run(out, *, live=False, export=False):
    out.mkdir(exist_ok=True, parents=True)
    folder = out if live else STUDY / "archive-coder"
    cache = folder / "completions.json"
    replies = read(cache) if cache.exists() else {}
    model = Coder(replies, live=live)

    def checkpoint(key):
        save(out / "partial.json", replies).replace(cache)
        if export:
            print("RETRIEVAL", json.dumps([key, replies[key]], separators=(",", ":")), flush=True)

    model.checkpoint = checkpoint
    result = {k: compare(k, model) for k in ("all", "strict")}
    used = {h for group in result.values() for e in group["episodes"] for h in e["model_calls"]}
    require(used == set(replies), "different set of cached calls")
    if not live:
        require(result == read(folder / "report.json"), "different result on replay")
    save(out / "report.json", result)
    print("RETRIEVAL_RESULT", digest(replies), digest(result), len(replies), flush=True)
    for k, r in result.items():
        print(
            k, {arm: [v["successes"], v["failed_builds"], v["requests"]] for arm, v in r["summary"].items()}
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "out/real-replay")
    parser.add_argument("--live", action="store_true")
    opt = parser.parse_args()
    run(opt.out, live=opt.live)
