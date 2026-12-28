"""Manual, network-free after installation. Linux and a pinned MuJoCo installation."""

from pathlib import Path
import json
import os
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.design import Build, draft
from forge.evidence import REF, records
from forge.io import STUDY, read, save
from forge.judge import official
from forge.search import propose


def cases(which, folder):
    if which == "baseline":
        for name in ("pair", "twin", "comet", "chain"):
            yield name, Path(f"examples/{name}.json"), "ramp", 1, None
    elif which == "diversity":
        for idx, spec in enumerate(read(STUDY / "diversity.json")):
            build = Build("pair", spec["width"], spec["gear"])
            prog = [dict(t=t, motor="all", level=l) for t, l in spec["events"]]
            name = f"{build.key}-d{idx}"
            path = draft(build, prog, 25, folder / "inputs" / (name + ".json"))
            yield name, path, "ramp", 1, None
    elif which == "rope":
        key = "rope-l1-sonnet"
        case = records()[key]
        yield key, REF / case["path"], case["bench"], case["level"], key
    elif which == "shortlist":
        for phase in (2, 1, 0):
            for width in (96, 112):
                if width == 96 and phase == 0:
                    continue
                build = Build("pair", width, "8:24")
                prog, gap = propose(build, build.compile(), {"bench": "ramp", "level": 1}, phase)
                name = f"{build.key}-p{phase}"
                path = draft(build, prog, gap, folder / "inputs" / (name + ".json"))
                yield name, path, "ramp", 1, None
    else:
        raise ValueError(which)


def main():
    which = os.getenv("RB_SUITE", "baseline")
    folder = Path("out/physics")
    folder.mkdir(parents=True, exist_ok=True)
    verdicts = []
    for name, path, bench, level, historical in cases(which, folder):
        result = official(path, bench, level, historical=historical)
        save(folder / f"{name}.json", result)
        print("RB_REPORT " + json.dumps({"id": name, **result}, separators=(",", ":")), flush=True)
        verdicts.append(result["passed"])
    if not verdicts or (not any(verdicts) if which in ("shortlist", "diversity") else not all(verdicts)):
        raise SystemExit("No verified pass or baseline drift")


if __name__ == "__main__":
    main()
