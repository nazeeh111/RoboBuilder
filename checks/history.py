"""Recompute comparisons using the code that was committed before their outcomes.

Needs a full checkout. Only fixed, project-owned Git objects are run. Originals
are unpacked away from the working tree. Later inputs must be JSON data, and
the expected comparison is never copied into the historical interpreter.
"""

from __future__ import annotations

import argparse
import io
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.release import json_round
from forge.io import ROOT, STUDY, digest, read, require, save

RESERVATION = "0e1e57c766da93648c81081285170584bfd8e5a8"
CONDITIONAL = "f0a716853440730da43f3f89c65670b4b4f9fcc8"


class Check(NamedTuple):
    revision: str
    inputs: tuple[str, ...]
    report: str
    instructions: str


def retry(cache, report):
    return Check(
        CONDITIONAL,
        ("rescue/oracle.json", cache),
        report,
        f"""
from checks.rescue import evaluate
from forge.coder import Generator
result = evaluate(read(STUDY / 'rescue/oracle.json'), Generator(read(STUDY / {cache!r})), out)
""",
    )


CASES = {
    "gallery": Check(
        "0acfca6a3498b10784fda41f75781cb20e519a4a",
        ("reserved.json", "motion-reserved.json"),
        "comparison.json",
        """
from forge.evaluate import evaluate
result = evaluate()
""",
    ),
    "coder": Check(
        "b9f24f425dc66b093066a119c82baa66afe69a40",
        ("coder/oracle.json", "coder/completions.json"),
        "coder/report.json",
        """
from forge.coder import Generator, study
result = study(Generator(read(STUDY / "coder/completions.json")), out, read(STUDY / "coder/oracle.json"))
""",
    ),
    "linux-coder": Check(
        "b9f24f425dc66b093066a119c82baa66afe69a40",
        ("coder/oracle.json", "linux/completions.json"),
        "linux/coder.json",
        """
from forge.coder import Generator, study
pool = read(STUDY / "linux/completions.json")
oracle = read(STUDY / "coder/oracle.json")
# The Linux cache also contains the follow-up. Find used keys from the old
# runner before giving it the exact first-study cache for its cost count.
scan = study(Generator(pool), out / 'scan', oracle)
keys = {k for row in scan['episodes'] for k in row['model_calls']}
result = study(Generator({k: pool[k] for k in keys}), out / 'first', oracle)
""",
    ),
    "archive": Check(
        "98b060e0df72f4c3d58399254f0b3ff310abd894",
        ("archive-coder/completions.json",),
        "archive-coder/report.json",
        """
from checks.archive_coder import Coder, compare
model = Coder(read(STUDY / 'archive-coder/completions.json'))
result = {k: compare(k, model) for k in ('all', 'strict')}
""",
    ),
    "linux-retry": retry("linux/completions.json", "linux/rescue.json"),
    "spatial": Check(
        "8c49a96dc782b4ff328a4a2147acbf30a1fe5a8c",
        ("spatial/oracle.json", "spatial/additional.json"),
        "spatial/report.json",
        """
from checks.rescue import evaluate
from forge.coder import Generator
original = read(STUDY / "linux/completions.json")
new = read(STUDY / "spatial/additional.json")
require(original.keys().isdisjoint(new), 'overwritten model call')
result = evaluate(read(STUDY / "spatial/oracle.json"), Generator({**original, **new}), out)
""",
    ),
    "refined": Check(
        "7adda81e8788c47c1d1137af33c25b87c56fab25",
        ("spatial/refined/oracle.json", "spatial/refined/additional.json"),
        "spatial/refined/report.json",
        """
from checks.rescue import evaluate
from forge.coder import Generator
cache = {}
for name in ("linux/completions.json", "spatial/additional.json", "spatial/refined/additional.json"):
    extra = read(STUDY / name)
    require(cache.keys().isdisjoint(extra), 'overwritten model call')
    cache.update(extra)
result = evaluate(read(STUDY / "spatial/refined/oracle.json"), Generator(cache), out)
""",
    ),
    "agreement": Check(
        "848bb40b38c7bc40a1d4e9ea5dec43e9110ec5db",
        ("agreement/oracle.json", "agreement/half.json", "agreement/additional.json"),
        "agreement/report.json",
        """
from checks.agreement_eval import CACHES, HOME, Generator, Policy, compare, fit, measure
require(fit() == read(HOME / 'fit.json'), 'development model changed')
cache = {}
for fname in (*CACHES, 'agreement/additional.json'):
    more = read(STUDY / fname)
    require(not cache.keys() & more.keys(), 'reply replacement')
    cache.update(more)
oracle = read(HOME / 'oracle.json')
result = compare(oracle, Generator(cache), out, Policy())
result.update(sensitivity=measure(oracle, read(HOME / 'half.json')))
""",
    ),
    "preflight": Check(
        "2c386378c1f02a06c799b8c05368e58d205404e0",
        ("harness/preflight.json",),
        "harness/value.json",
        """
from checks.preflight import compute
result = compute(read(STUDY / 'harness/preflight.json'))
""",
    ),
    "mac-retry": retry("rescue/completions.json", "rescue/report.json"),
}

PREAMBLE = """
from forge.io import ROOT, STUDY, read, require, save
from pathlib import Path
require(ROOT.resolve() == Path.cwd(), "historical Python path escaped checkout")
out = ROOT / 'out'
out.mkdir()
"""


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT)


def added_after(revision, relative):
    path = "study/" + relative
    require(relative.endswith(".json"), "only allow listed JSON observations")
    commits = git("log", "--first-parent", "--diff-filter=A", "--format=%H", "--", path).decode().split()
    require(len(commits) == 1, f"{path} needs full linear provenance")
    first = commits[0]
    require(first != revision, f"{path} already in verification revision")
    git("merge-base", "--is-ancestor", revision, first)
    require(git("show", first + ":" + path) == (ROOT / path).read_bytes(), f"{path} changed after deposit")
    return first


def replay(case):
    lock = case.revision
    git("merge-base", "--is-ancestor", RESERVATION, lock)
    provenance = {key: added_after(lock, key) for key in (*case.inputs, case.report)}
    for name in case.inputs:
        git("merge-base", "--is-ancestor", provenance[name], provenance[case.report])
    archive = git(
        "archive",
        "--format=tar",
        lock,
        "forge",
        "checks",
        "study",
        "examples",
        "robobuilder",
        "native",
        "reference_results",
        "agent_docs",
    )
    with tempfile.TemporaryDirectory(prefix="robobuilder-lock-") as tmp:
        directory = Path(tmp)
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
            require(all(e.isfile() or e.isdir() for e in tar), "unexpected file type in fixed archive")
            tar.extractall(directory, filter="data")
        require(not (directory / "study" / case.report).exists(), "prior report present at lock")
        for key in case.inputs:
            data = (STUDY / key).read_bytes()
            dest = directory / "study" / key
            dest.parent.mkdir(exist_ok=True, parents=True)
            with dest.open("xb") as f:
                f.write(data)
        command = PREAMBLE + case.instructions + "\nsave(out / 'observed.json', result)\n"
        subprocess.run([sys.executable, "-B", "-c", command], cwd=directory, check=True)
        actual = read(directory / "out/observed.json")
    expected = read(STUDY / case.report)
    require(json_round(actual) == json_round(expected), f"older code disagrees with {case.report}")
    return {
        "lock": lock,
        "added": provenance,
        "report": case.report,
        "digest_at_10_decimals": digest(json_round(actual)),
        "exact_values": actual == expected,
    }


def audit(checks):
    require(git("rev-parse", "--is-shallow-repository").strip() == b"false", "use a full Git checkout")
    for name in ("PROTOCOL.md", "split.json"):
        require(
            git("show", RESERVATION + ":study/" + name) == (STUDY / name).read_bytes(), "reservation drift"
        )
    result = {}
    for name, case in checks.items():
        print("Replaying", name, "from", case.revision[:10], flush=True)
        result[name] = replay(case)
        print("Matched", case.report, "exact values", result[name]["exact_values"], flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "out/chronology.json")
    opt = parser.parse_args()
    proof = audit(CASES)
    # Preserve CPU-dependent exactness flags in each new receipt.
    recorded = read(STUDY / "chronology.json")
    require(proof.keys() == recorded.keys(), "missing archived comparison")
    for key, details in proof.items():
        for field in ("lock", "added", "report"):
            require(details[field] == recorded[key][field], "historical revision changed")
        # Recompute the submitted digest separately from the replay.
        original = read(STUDY / details["report"])
        require(
            digest(json_round(original)) == recorded[key]["digest_at_10_decimals"],
            "archived report digest drift",
        )
    save(opt.out, proof)
