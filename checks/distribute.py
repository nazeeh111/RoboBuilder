"""Generate or audit the portable assemblies. Excludes research data and footage."""

from __future__ import annotations

import argparse
from pathlib import Path
import json
import tempfile
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.io import ROOT, require, sha
from forge.package import named, archive, verify, motor_test

KITS = {"Ridge96": "ridge96", "Ridge112": "ridge112", "Star8": "star8", "RopeRetest": "rope"}


def inspect_zip(path):
    with ZipFile(path) as z:
        members = set(z.namelist())
        require(
            z.testzip() is None and len(members) == len(z.namelist()), "damaged or duplicate archive member"
        )
        manifest = json.loads(z.read("manifest.json"))
        require(members == set(manifest["files"]) | {"manifest.json"}, "unexpected package member")
        for name in members:
            rel = Path(name)
            require(
                not rel.is_absolute() and ".." not in rel.parts and not name.startswith("."),
                "unsafe archive member",
            )
            data = z.read(name)
            for forbidden in (b"/Users/", b"file:///", b"BEGIN PRIVATE KEY", b"ghp_", b"sk-proj-"):
                require(forbidden not in data, f"private string in {name}")
            require(
                rel.suffix.lower() not in (".mp4", ".mov", ".gif", ".gguf", ".dylib"),
                "external media or runtime",
            )
        with tempfile.TemporaryDirectory() as tmp:
            z.extractall(tmp)
            require(verify(tmp) == manifest, "archive manifest mismatch")
            require("No device opened" in motor_test(tmp), "unexpected controller behavior")
    return manifest


def generate(dest):
    store = dest / "builds"
    require(not store.exists(), "choose a fresh destination")
    store.mkdir(parents=True)
    for name, variant in KITS.items():
        folder = dest / name
        with tempfile.TemporaryDirectory() as tmp:
            info = named(variant, folder, tmp)
        path = store / (name + ".zip")
        archive(folder, path)
        inspect_zip(path)
        print(name, info["variant"], sha(path), flush=True)
    (store / "SHA256SUMS").write_text("".join(f"{sha(p)}  {p.name}\n" for p in sorted(store.glob("*.zip"))))


def check(dest):
    listing = {k + ".zip": v for k, v in KITS.items()}
    store = dest / "builds"
    hashes = {}
    for line in (store / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ")
        require(name in listing and name not in hashes, "unknown package")
        hashes[name] = digest
    require(set(hashes) == set(listing), "missing release checksum")
    for file, expected in hashes.items():
        p = store / file
        require(sha(p) == expected, "ZIP digest mismatch")
        manifest = inspect_zip(p)
        print("Verified", file, manifest["design_sha256"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.check:
        check(args.out or ROOT)
    else:
        generate(args.out or ROOT / "out/distribution")
