"""Recompute the locked historical comparison. Read the pinned gallery only on explicit refresh."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from forge.evidence import dataset, pair_index, audit_split
from forge.evaluate import evaluate, freeze_inputs
from forge.io import STUDY, digest, read, require, save
from forge.videos import extract


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gallery", type=Path, help="directory of the authors' GitHub Pages checkout")
    parser.add_argument("--output", type=Path, default=Path("out/evaluation.json"))
    args = parser.parse_args()
    require(freeze_inputs() == read(STUDY / "freeze.json"), "analysis drift")
    if args.gallery:
        index = pair_index(args.gallery, "reserved")
        dev, _ = dataset("development")
        matched, excluded = dataset("reserved", index)
        audit_split(dev, matched)
        print(len(matched), "matched", len(excluded), "excluded", flush=True)
        # Refuse to overwrite previously acquired outcomes on decoder or data drift.
        for key, obj in (("reserved.json", index),):
            path = STUDY / key
            if path.exists():
                require(read(path) == obj, f"{key} changed")
            else:
                save(path, obj)
        motion = extract(args.gallery, "reserved")
        dest = STUDY / "motion-reserved.json"
        if dest.exists():
            require(motion == read(dest), "decoder drift, keep the original index")
        else:
            save(dest, motion)
    report = evaluate()
    save(args.output, report)
    print("Report digest", digest(report))
    print("Errors", report["prediction"]["summary"])
    print("Decisions", report["menu"]["summary"])


if __name__ == "__main__":
    main()
