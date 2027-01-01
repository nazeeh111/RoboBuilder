"""Require independent JS replays for every stored optical decision, including fallbacks."""

from __future__ import annotations

import json
import subprocess

from checks.motion.preload_test import FIRST, RETRY, inputs, plan, unpack
from forge.io import ROOT, encode, read, require
from forge.repair.chassis import HERE
from forge.repair.passage import one

SCRIPT = """
const fs=require('node:fs'),data=JSON.parse(fs.readFileSync(0,'utf8'));
const core=require('./forge/viewer/repair/preload-reader.js');
const bare=require('./forge/viewer/repair/passage-reader.js');
const out=data.preload.map(({args,frame,samples})=>core.check(
 samples.map(v=>Buffer.from(v,'hex')), args.camera,frame,args.times,args.mode,true).event);
const events=data.bare.map(row=>{
 const t={patches:[],votes:[]};
 for(const patch of row.patches)bare.tick(t,patch,row.slots);
 return t.event??{frame:t.patches.length-1,reason:'incomplete',ms:null};
});
process.stdout.write(JSON.stringify([out,events]));
"""


def compare(first_only=False):
    probes = []
    events = []
    cases = plan()
    for stage, path in (("first", FIRST), ("retry", RETRY)):
        if first_only and stage == "retry":
            continue
        for key, r in read(path)["runs"].items():
            item = cases[key]
            readings = {"first": r} if stage == "first" else {k: r[k] for k in ("live", "guard")}
            for arm, row in readings.items():
                args = inputs(item, stage, arm)
                e, series, _ = unpack(row["sensor"], args)
                probes.append({"args": args, "frame": item["frame"], "samples": [x.hex() for x in series]})
                events.append(e)
    from forge.repair.beam import TIMES
    from forge.repair.mount import SMALL

    images = []
    emitted = []
    for kind in ("beam", "mount", "rise"):
        for stage in ("first", "retry"):
            data = read(HERE / (kind + "-" + stage + ".json"))["runs"]
            for group in data.values():
                for r in [group] if stage == "first" else group.values():
                    if "patches" not in r:
                        continue
                    small = r.get("small", False)
                    images.append({"patches": r["patches"], "slots": SMALL if small else TIMES})
                    emitted.append(one(r["patches"], small))
    result = subprocess.check_output(
        ["node", "-e", SCRIPT], cwd=ROOT, input=encode({"preload": probes, "bare": images})
    )
    q, base = json.loads(result)
    require(q == events, "browser and worker disagree on preloaded observations")
    require(base == emitted, "browser and worker disagree on ordinary wheel observations")
    print("PIXEL PARITY", len(events), "preloaded decisions and", len(emitted), "ordinary traces")
    return len(events) + len(emitted)


if __name__ == "__main__":
    compare()
