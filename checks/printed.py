"""Compare the shipped wheel to the official CadQuery exporter and rejudge the complete build."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.io import require
from forge.judge import official
from forge.printable import DESIGN, PART, export


def main():
    out = Path("out/printed")
    report = export(out)
    import trimesh
    import numpy as np

    (out / "cad").mkdir(exist_ok=True)
    subprocess.run(
        [sys.executable, "scripts/export_printed_part.py", str(PART / "cad_script.py"), str(out / "cad")],
        check=True,
    )
    a = trimesh.load(out / "cad/part_print.stl", force="mesh")
    b = trimesh.load(out / "print/wheel.stl", force="mesh")
    require(a.is_volume and b.is_volume, "print is not a closed, oriented volume")
    require(np.allclose(np.sort(a.extents), np.sort(b.extents), atol=0.1), "print envelope drift")
    require(abs(a.volume / b.volume - 1) < 0.005, "print volume drift")
    print("Print comparison", a.extents, b.extents, a.volume, b.volume, flush=True)
    verdict = official(DESIGN, "steps", 3)
    print(
        "RB_REPORT " + json.dumps({"id": "star8", "print": report, **verdict}, separators=(",", ":")),
        flush=True,
    )
    require(verdict["passed"], "current rules did not accept the stair design")


if __name__ == "__main__":
    main()
