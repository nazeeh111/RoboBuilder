"""Physical-parameter falsification probe. No gallery labels or videos are read here."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.evidence import REF, SPLIT, records
from forge.io import ROOT, read, save, sha
from robobuilder import courses
from robobuilder.simulate import run


def sample(split):
    rows = records()
    if split == "development":
        # Two control builds and two observed mismatches. Not a prevalence estimate.
        return [rows[k] for k in ("ramp-l1-opus", "ramp-l1-sonnet", "rope-l1-sonnet", "wall-l1-sol")]
    if split != "reserved":
        raise ValueError(split)
    # Lock one small, relatively quick unprinted build per geometry without opening outcomes.
    return [
        min(
            (r for r in rows.values() if r["bench"] == bench and not r["specs"]),
            key=lambda r: (r["pieces"] * r["sim_s"], r["id"]),
        )
        for bench in SPLIT["reserved"]
    ]


def contrast():
    base = read(ROOT / "robobuilder/sim/params/learned.json")
    for name in ("mu_tyre_floor", "mu_tyre_ramp", "mu_tyre_rod", "mu_rod"):
        base["params"][name] *= 0.8
    base["note"] = "Predeclared contact sensitivity probe, 80% of matching nominal friction."
    return base


def main():
    if len(sys.argv) != 2:
        raise SystemExit("use development or reserved")
    folder = Path("out/physics")
    params = save(folder / "contact.json", contrast())
    for row in sample(sys.argv[1]):
        rules = row["rules"]
        env = courses.rules_env(**{k: v for k, v in rules.items() if k in ("start_boards", "max_chains")})
        result = {
            "id": row["id"],
            "design_sha256": row["design_sha256"],
            "probe_sha256": sha(params),
            "role": "plain_only",
        }
        for name, file in (("nominal", "robobuilder/sim/params/learned.json"), ("probe", str(params))):
            with TemporaryDirectory() as tmp:
                r = run(
                    str(REF / row["path"]),
                    row["bench"],
                    row["level"],
                    env=env,
                    video=False,
                    printed_specs=[str(REF / s) for s in row["specs"]],
                    out_dir=tmp,
                    params=str(Path(file).resolve()),
                )
            result[name] = {
                key: r.get(key)
                for key in ("crossed", "time_s", "max_progress", "failure", "error", "diverged", "_wall_s")
            }
            if r.get("error"):
                print("No verdict", row["id"], r["error"], flush=True)
        save(folder / f"probe-{row['id']}.json", result)
        print("RB_REPORT " + json.dumps(result, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
