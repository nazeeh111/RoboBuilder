"""An offline portable workbench made from the four releases and synthetic videos only."""

from __future__ import annotations

from base64 import b64encode
from html.parser import HTMLParser
from pathlib import Path
import shutil
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from .io import ROOT, STUDY, save, read, require, sha
from .package import verify
from .report import create
from .lab import MARK

SCENES = {
    "overrun": ("overrun", False),
    "slip": ("slip", False),
    "load": ("load", False),
    "agreement": ("load", True),
}
KITS = ("Ridge96", "Ridge112", "Star8", "RopeRetest")


class Links(HTMLParser):
    def __init__(self, root, page):
        super().__init__()
        self.page = page
        self.root = root
        self.n = 0

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key not in ("src", "href"):
                continue
            p = urlsplit(value)
            if not p.path or p.scheme in ("https", "data"):
                continue
            target = (self.page.parent / unquote(p.path)).resolve()
            require(
                not p.scheme and not p.netloc and target.is_relative_to(self.root) and target.is_file(),
                f"missing workbench link {value}",
            )
            self.n += 1


def collect(folder):
    """Recompute the exact portable allowlist, never archive arbitrary directory contents."""
    root = folder.resolve()
    included = set()

    def include(path):
        require(
            path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root),
            "unsafe workbench entry",
        )
        name = path.relative_to(root).as_posix()
        require(not any(part.startswith(".") for part in path.relative_to(root).parts), "hidden entry")
        included.add(name)

    def kit(base):
        m = verify(base)
        for name in [*m["files"], "manifest.json"]:
            include(base / name)
        return m

    for variant in KITS:
        kit(root / "builds" / variant)
    for key, (scene, agreement) in SCENES.items():
        base = root / "lab" / key
        r = read(base / "lab.json")
        require(
            r["physical_trials"] == 0
            and r["physical_pass"] is None
            and r["scene"] == scene
            and r["policy"] == ("agreement" if agreement else "conditional"),
            "unrecognized demonstration",
        )
        for field in ("index.html", "lab.json", "inventory.json", "selection.json"):
            include(base / field)
        if r["forecast_fingerprint"]:
            include(base / "forecast.json")
            require(read(base / "forecast.json")["model"]["synthetic"] is True, "unexpected field forecast")
        if len(r["stages"]) > 1:
            include(base / "proposal.json")
        require(1 <= len(r["stages"]) <= 2, "unexpected number of stages")
        for i, s in enumerate(r["stages"]):
            expected = "first" if i == 0 else "next"
            require(
                s["folder"] == expected
                and s["video"] == expected + "-SIM.mp4"
                and s["synthetic"]
                and s["physical_pass"] is None,
                "not a virtual trial",
            )
            require(kit(base / expected)["design_sha256"] == s["design_sha256"], "incorrect trial assignment")
            clip = base / s["video"]
            require(
                sha(clip) == s["clip_sha256"] and MARK.encode() in clip.read_bytes(),
                "not a marked synthetic camera clip",
            )
            include(clip)
    for name in (
        "NOTICE.md",
        "LICENSE",
        "LICENSE-DATA",
        "LICENSE-BSD",
        "OFL.txt",
        "index.html",
        "evidence.html",
    ):
        include(root / name)
    for name in ("ridge96", "rope", "insertion", "star8"):
        include(root / "figures" / (name + ".png"))
    from .cameras import verify as verify_cameras

    for name in verify_cameras(root):
        include(root / "cameras" / name)
    links = 0
    for name in sorted(included):
        content = (root / name).read_bytes()
        require(
            not any(
                t in content for t in (b"/Users/", b"file:///", b"ghp_", b"sk-proj-", b"BEGIN PRIVATE KEY")
            ),
            "local information in export",
        )
        if name.endswith(".html"):
            parser = Links(root, root / name)
            parser.feed(content.decode())
            parser.close()
            links += parser.n
    require(links >= 28, "incomplete offline navigation")
    return sorted(included)


def finish(folder, archive=None):
    """Materialize the index and report after all four camera replays are available."""
    folder = Path(folder)
    assets = ROOT / "forge/viewer"
    for file in ("LICENSE", "LICENSE-DATA", "LICENSE-BSD"):
        shutil.copyfile(ROOT / file, folder / file)
    notice = (ROOT / "NOTICE.md").read_text().replace("forge/viewer/fonts/OFL.txt", "OFL.txt")
    (folder / "NOTICE.md").write_text(notice + "\n" + (STUDY / "harness/CREDIT.md").read_text())
    shutil.copyfile(assets / "fonts/OFL.txt", folder / "OFL.txt")
    (folder / "figures").mkdir(exist_ok=True)
    for key in ("ridge96", "insertion", "rope", "star8"):
        shutil.copyfile(ROOT / "docs/figures" / (key + ".png"), folder / "figures" / (key + ".png"))
    report = read(STUDY / "comparison.json")["prediction"]
    require(
        (report["accepted"], report["matched"], report["summary"]["upstream"]["false_passes"])
        == (40, 35, 12),
        "overview counts drifted",
    )
    blocks = "<b></b>" * 23 + '<b class="failed"></b>' * 12 + '<b class="absent"></b>' * 5
    page = (assets / "workbench.html").read_text().replace("@TRACK@", blocks)
    page = page.replace("@FONT@", b64encode((assets / "fonts/PlexSans.ttf").read_bytes()).decode())
    page = page.replace("@OFL@", (assets / "fonts/OFL.txt").read_text())
    (folder / "index.html").write_text(page)
    create(folder / "evidence.html")
    from .cameras import export as export_cameras

    export_cameras(folder)
    files = collect(folder)
    save(folder / "contents.json", {item: sha(folder / item) for item in files})
    if archive:
        out = Path(archive)
        require(
            not out.resolve().is_relative_to(folder.resolve()) and not out.exists(),
            "choose a new external ZIP",
        )
        out.parent.mkdir(exist_ok=True, parents=True)
        with ZipFile(out, "x") as z:
            for file in [*files, "contents.json"]:
                item = ZipInfo("RoboBuilder/" + file, (2026, 1, 1, 0, 0, 0))
                item.create_system = 3
                item.external_attr = 0o100644 << 16
                z.writestr(item, (folder / file).read_bytes(), compress_type=ZIP_DEFLATED)
        with ZipFile(out) as z:
            require(z.testzip() is None and len(z.namelist()) == len(files) + 1, "portable ZIP drift")
    return folder / "index.html"


def build(folder, archive=None, *, tested=None):
    from checks.distribute import check
    from .lab import run

    folder = Path(folder)
    require(not folder.exists() or not any(folder.iterdir()), "select an empty workbench folder")
    if archive:
        require(
            not Path(archive).exists() and not Path(archive).resolve().is_relative_to(folder.resolve()),
            "choose a new ZIP outside the workbench folder",
        )
    check(ROOT)
    for kit in KITS:
        dest = folder / "builds" / kit
        with ZipFile(ROOT / "builds" / (kit + ".zip")) as z:
            z.extractall(dest)
    for name, (scene, agreement) in SCENES.items():
        target = folder / "lab" / name
        if tested:
            # Only used inside checkout acceptance with freshly generated test cases.
            shutil.copytree(Path(tested) / name, target, ignore=shutil.ignore_patterns("work", "source"))
        else:
            run(target, scene, agreement=agreement, measure=not agreement)
            print("Prepared virtual camera", name, flush=True)
    return finish(folder, archive)
