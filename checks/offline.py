"""Open the verified build guides, repair desk and evidence from one folder. Standard library only."""

import argparse
import base64
import hashlib
import re
import stat
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SETS = {
    "builds": {"Ridge96", "Ridge112", "RopeRetest", "Star8"},
    "builds/repair": {
        "CameraBrake",
        "Joint-K88",
        "LandingB88",
        "MotionStudy",
        "P88",
        "P88Fixed",
        "P96",
        "RepairDesk",
        "Restart",
        "V88",
        "V96",
    },
    "study/cause": {"Investigation"},
}
ASSETS = {
    "index.html": "checks/motion/offline.html",
    "ridge96.png": "docs/figures/ridge96.png",
    "PlexSans.ttf": "forge/viewer/fonts/PlexSans.ttf",
    "PlexMono.ttf": "forge/viewer/fonts/PlexMono.ttf",
    "OFL.txt": "forge/viewer/fonts/OFL.txt",
    "LICENSE": "LICENSE",
    "NOTICE.md": "NOTICE.md",
    "LICENSE-DATA": "LICENSE-DATA",
    "LICENSE-BSD": "LICENSE-BSD",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def members(raw):
    with ZipFile(BytesIO(raw)) as opened:
        files = opened.infolist()
        require(
            0 < len(files) <= 256 and sum(f.file_size for f in files) < 32_000_000, "unexpected archive size"
        )
        seen = set()
        for f in files:
            k = f.filename
            require(
                re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*(?:/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*)*", k)
                and all(not v.endswith(".") for v in k.split("/"))
                and k.casefold() not in seen
                and stat.S_ISREG(f.external_attr >> 16),
                "unsafe or repeated name",
            )
            seen.add(k.casefold())
            yield k, opened.read(f)


class Contents(HTMLParser):
    def __init__(self, files):
        super().__init__()
        self.files = files
        self.links = []

    def handle_starttag(self, tag, attrs):
        for key, name in attrs:
            if key in ("href", "src"):
                require(name in self.files, "missing or external destination " + str(name))
                if tag == "a":
                    self.links.append(name)


def collect():
    # Read all sources and validate the exact member list before the first output write.
    files = {k: (ROOT / p).read_bytes() for k, p in ASSETS.items()}
    for font in ("PlexSans.ttf", "PlexMono.ttf"):
        embed = b"data:font/ttf;base64," + base64.b64encode(files.pop(font))
        files["index.html"] = files["index.html"].replace(font.encode(), embed)
    for directory, expected in SETS.items():
        base = ROOT / directory
        remaining = {k + ".zip" for k in expected}
        for line in (base / "SHA256SUMS").read_text().splitlines():
            signature, name = line.split("  ")
            require(name in remaining, "unexpected download " + name)
            remaining.remove(name)
            source = base / name
            require(not source.is_symlink(), "unexpected link")
            archive = source.read_bytes()
            require(sha(archive) == signature, "changed download " + name)
            for k, v in members(archive):
                files[Path(name).stem + "/" + k] = v
        require(not remaining, "missing downloads " + str(remaining))
    page = Contents(files)
    page.feed(files["index.html"].decode("utf-8"))
    require({k.split("/")[0] for k in page.links} == set.union(*SETS.values()), "incomplete start page")
    files["SHA256SUMS"] = "".join(sha(v) + "  " + k + "\n" for k, v in sorted(files.items())).encode()
    return files


def bundle(folder, zip_path=None):
    require(not folder.exists() and not folder.is_symlink(), "choose a new folder")
    if zip_path:
        require(
            not zip_path.exists()
            and not zip_path.is_symlink()
            and zip_path.suffix == ".zip"
            and folder.resolve() not in zip_path.resolve().parents
            and folder.resolve() != zip_path.resolve(),
            "use a new ZIP path outside the output folder",
        )
    files = collect()
    # Some managed workspaces allow new files but block directory renames.
    # Create exclusively and publish the start page only after all of its targets.
    folder.mkdir(parents=True, exist_ok=False)
    for k in sorted(files, key=lambda k: (k == "index.html", k == "SHA256SUMS", k)):
        p = folder / k
        p.parent.mkdir(parents=True, exist_ok=True)
        require(p.resolve().is_relative_to(folder.resolve()), "link outside destination")
        with p.open("xb") as f:
            f.write(files[k])
        require(p.read_bytes() == files[k], "copy failed " + k)
    if zip_path:
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(zip_path, "x") as z:
            for name, b in sorted(files.items()):
                entry = ZipInfo("RoboBuilder/" + name, (2026, 1, 1, 0, 0, 0))
                entry.external_attr = 0o100644 << 16
                z.writestr(entry, b, compress_type=ZIP_DEFLATED, compresslevel=6)
        with ZipFile(zip_path) as z:
            require(
                len(z.infolist()) == len(files)
                and all(z.read("RoboBuilder/" + k) == v for k, v in files.items()),
                "archive changed",
            )
        print("ZIP", zip_path, sha(zip_path.read_bytes()))
    print(len(files), "verified files. Open", folder / "index.html")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("out/Offline"))
    p.add_argument("--zip", type=Path)
    args = p.parse_args()
    bundle(args.out, args.zip)
