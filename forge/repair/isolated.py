"""Execute the decision code with no study files or evaluator in its working tree.

This is a reproducibility barrier against accidental information leakage.
It is not a general sandbox for untrusted code.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from forge.io import ROOT, digest, encode, require, sha

SOURCES = (
    "io.py",
    "repair/video.py",
    "repair/surfaces.py",
    "repair/policy.py",
    "repair/editor.py",
    "repair/worker.py",
)


def version():
    return digest({k: sha(ROOT / "forge" / k) for k in SOURCES})


def isolate(menu, models, fit, tickets):
    """Strip identity and camera metadata before sending requests, even to the baselines."""
    requests = []
    for item in tickets:
        require(set(item) == {"first", "x", "surface", "landing_mm"}, "non-camera observation field")
        requests.append(dict(item))
    payload = encode({"menu": menu, "models": models, "fit": fit, "tickets": requests})
    with tempfile.TemporaryDirectory(prefix="video-only-") as tmp:
        folder = Path(tmp)
        for name in SOURCES:
            dst = folder / "forge" / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "forge" / name, dst)
        run = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                "-c",
                "import sys;sys.path.insert(0,'.');from forge.repair.worker import main;main()",
            ],
            cwd=folder,
            input=payload,
            capture_output=True,
            timeout=1800,
            check=False,
        )
        require(run.returncode == 0, run.stderr.decode(errors="replace")[-960:])
        predictions = json.loads(run.stdout)
    require(len(predictions) == len(requests), "missing prediction")
    return predictions
