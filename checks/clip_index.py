"""Digest original public gallery media. No video bytes are included."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.io import read, save, sha, require, STUDY
from forge.evidence import SITE, gallery


def main(folder):
    site = gallery(folder)
    records = [
        {"path": p.relative_to(site).as_posix(), "sha256": sha(p)}
        for p in sorted((site / "assets/vid").rglob("*.mp4"))
    ]
    require(len(records) == 237, "unexpected gallery membership")
    index = {"source": SITE, "media": records}
    target = STUDY / "media.json"
    if not target.exists():
        save(target, index)
    require(read(target) == index, "recorded media have changed")
    print(len(records), "source files", len({r["sha256"] for r in records}), "distinct digests")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
