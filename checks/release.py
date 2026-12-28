"""Linux checkout acceptance. No live port, API key, simulator patch or private dataset."""
from pathlib import Path
import os
import subprocess
import sys
import json
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from forge.io import ROOT, STUDY, read, save, sha, require
from forge.report import create
from forge.loop import replay
from forge.package import named, archive, verify, motor_test
from forge.evaluate import evaluate


def main():
    base=Path("out/release")
    kit=base/"Ridge96"
    named("ridge96",kit,base/"inputs",rerun=True)
    print(motor_test(kit))
    verify(kit)
    judge=read(kit/"checks.json")["judge"]
    print("RB_REPORT "+json.dumps({"id":"release", **judge},separators=(",",":")),flush=True)
    archive(kit,base/"Ridge96.zip")
    res=replay(base/"gallery")
    print(res["case"],res["media"],res["diagnosis"]["action"],flush=True)
    actual=evaluate()
    expected=read(STUDY/"comparison.json")
    require(actual["menu"]["summary"]==expected["menu"]["summary"],"comparison drift")
    named("star8",base/"Star8",base/"print-inputs")
    print(motor_test(base/"Star8"))
    create(base/"evidence.html")
    print("Release accepted",flush=True)


if __name__=="__main__":
    main()
