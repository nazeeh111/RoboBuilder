"""Check the entire browser policy against all locked anonymous first-view predictions."""

from __future__ import annotations

import argparse
import json
import subprocess

from checks.motion.report import archive, data
from forge.io import ROOT, digest, encode, require
from forge.repair.engine import drawing
from forge.repair.studio import GROUPS, drawing_data, public_model


def inputs(kind):
    lib = public_model("new" if kind == "parts" else kind)
    proposals, clips, _, _, _, proofs = archive(kind)
    tickets, expected = [], []
    for name, row in sorted(clips.items()):
        x = proposals[name]
        obs = data("parts-picks")["clips"][name] if kind == "parts" else row
        if kind == "field":
            board = row["drawing"]
        elif kind == "ridge":
            board = {"surface": "ramp", "landing_mm": 352}
        else:
            board = {k: row[k] for k in ("surface", "landing_mm", "dimension") if k in row}
        draw = drawing(lib["group"], board)
        key = row["start"]
        request = [key, obs["decoded"], drawing_data(draw)]
        if kind == "field":
            tickets.append([key, obs["estimate"], drawing_data(draw), "auto"])
            expected.append(data("field-picks")["estimated"][name]["clearance"])
        if kind in ("wheel", "compact", "field"):
            tickets.append([*request, "auto"])
            expected.append(x["clearance"])
            continue
        tickets.append([*request, "motion"])
        expected.append(x["motion"])
        ms = x["retime"]
        proposal = key + "@" + str(ms)
        if kind != "parts":
            approved = proposal if proofs.get(proposal, {}).get("passed") else None
            tickets.append([*request, "retime"])
            expected.append(approved)
            tickets.append([*request, "auto"])
            expected.append(approved or x["motion"])
    return lib, tickets, expected


def compare(kind):
    lib, tickets, expected = inputs(kind)
    result = subprocess.run(
        [
            "node",
            "-e",
            """
    const policy=require('./forge/viewer/repair/policy.js');
    const {lib,tickets}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
    const answers=tickets.map(request=>policy.advise(lib,...request).chosen);
    process.stdout.write(JSON.stringify(answers));""",
        ],
        cwd=ROOT,
        input=encode({"lib": lib, "tickets": tickets}),
        capture_output=True,
        timeout=2400,
        check=False,
    )
    require(result.returncode == 0, result.stderr.decode()[-600:])
    actual = json.loads(result.stdout)
    differences = [
        (i, a, b, tickets[i][0], tickets[i][-1])
        for i, (a, b) in enumerate(zip(expected, actual, strict=True))
        if a != b
    ]
    print(kind, len(expected), digest(expected), "mismatches", len(differences), differences[:6], flush=True)
    require(not differences, "browser action drift")
    return len(expected)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--groups", nargs="+", default=(*GROUPS, "parts"))
    args = p.parse_args()
    print("PARITY", sum(compare(g) for g in args.groups))
