"""Rebuild a portable workbench in a clean checkout and verify its extracted contents."""

from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile
from tempfile import TemporaryDirectory
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.workbench import build, collect
from forge.io import read, sha, require


def main():
    root = Path("out/release")
    path = root / "RoboBuilder.zip"
    build(root / "workbench", path, tested=root)
    with TemporaryDirectory() as tmp:
        with ZipFile(path) as z:
            z.extractall(tmp)
        base = Path(tmp) / "RoboBuilder"
        files = collect(base)
        require(
            read(base / "contents.json") == {name: sha(base / name) for name in files}, "changed portable kit"
        )
        require(len(files) + 1 == len(z.namelist()), "unexpected extra files")
        require(all(s.endswith("-SIM.mp4") for s in files if s.endswith(".mp4")), "field media in export")
        print("Portable workbench", len(files), "verified members and relative links", flush=True)


if __name__ == "__main__":
    main()
