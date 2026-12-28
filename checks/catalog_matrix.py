"""Survey one current-rule static candidate per task, with no success claim."""

from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.catalog import seed_pool, absolute_program, evidence_for
from forge.io import read, save
from forge.evidence import REF
from forge.design import inspect
from robobuilder import courses
from forge.assembly import sequence


def probe(task, folder):
    pool = seed_pool(task, True)
    state = {
        "released": len(pool),
        "inventory_candidates": sum(not r["excluded"] for r in pool),
        "checked": [],
        "current_static": None,
    }
    course = courses.task(task["bench"], task["level"])
    for item in pool:
        if item["excluded"]:
            continue
        path = REF / item["parent"]
        raw = read(path)
        entry = {"source": item["parent"]}
        state["checked"].append(entry)
        try:
            program = absolute_program(path, course, item["recorded_s"])
            if raw.get("motor_program") != program:
                raw["motor_program"] = program
                path = save(folder / "proposals" / item["parent"], raw)
            label = evidence_for(courses.task_id(task["bench"], task["level"]), raw, item["specs"])
            if label is not None and label["recorded_crossing"] is False:
                entry["errors"] = ["proposed program matches an observed failure"]
                continue
            result = inspect(path, task)
            if not result["ok"]:
                entry["errors"] = result["errors"][:3]
                continue
            family = "star" if item["printed"] else "catalog"
            steps = sequence(raw, family, result)
            entry.update(
                sha256=result["design_sha256"],
                parts=sum(result["bom"].values()),
                warnings=len(result["warnings"]),
                stages=len(steps),
            )
            state["current_static"] = item["parent"]
            break
        except (ValueError, KeyError) as e:
            entry["errors"] = [str(e)]
    return state


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("out/catalog-survey"))
    args = parser.parse_args()
    states = {}
    for bench in courses.BENCHES:
        for level in courses.LEVELS:
            key = f"{bench}_L{level}"
            state = probe({"bench": bench, "level": level, "inventory": "upstream"}, args.out)
            states[key] = state
            save(args.out / "coverage.json", states)
            print(key, state["inventory_candidates"], state["current_static"], flush=True)
    print("current static coverage", sum(bool(x["current_static"]) for x in states.values()), len(states))


if __name__ == "__main__":
    main()
