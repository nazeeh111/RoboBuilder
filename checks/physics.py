"""Run the official judge and retain compact, design-bound verdicts."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
from robobuilder.simulate import verdict

out = Path("out/physics")
out.mkdir(parents=True, exist_ok=True)
for name in ("pair", "twin", "comet", "chain"):
    path = Path(f"examples/{name}.json")
    result = verdict(str(path), "ramp", 1, out_root=str(out / name))
    result.update(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                  mujoco=importlib.metadata.version("mujoco"), course="ramp_L1")
    (out / f"{name}.json").write_text(json.dumps(result, indent=2) + "\n")
    print(name, result, flush=True)
    if not result["passed"]:
        raise SystemExit(f"{name} did not pass")
