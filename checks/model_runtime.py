"""Acquire public, content-pinned CPU test dependencies in an ignored checkout directory.

Only direct public HTTPS reads, no API account, provider inference or model server.
The only program run after unpacking is the digest-pinned upstream llama.cpp CLI.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sys
import tarfile
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.coder import MODEL, VERSION
from forge.io import ROOT, require

ARCHIVE = "llama-b13741-bin-ubuntu-x64.tar.gz"
DIST = "dda15a9f84e1ce4931411e67c59cda3fd79e599b293f6414f4fe41cd4bae6c00"


def download(url, path, expected_size, expected_digest):
    if not path.exists():
        path.parent.mkdir(exist_ok=True, parents=True)
        request = Request(url, headers={"User-Agent": "RoboBuilder-reproduction/1"})
        try:
            with urlopen(request, timeout=100) as src, tempfile.TemporaryDirectory(dir=path.parent) as tmp:
                require(src.status == 200 and src.url.startswith("https://"), "incomplete dependency")
                temp = Path(tmp) / "file"
                with temp.open("xb") as f:
                    for chunk in iter(lambda: src.read(1024 * 1024), b""):
                        require(f.tell() + len(chunk) <= expected_size, "oversized file")
                        f.write(chunk)
                require(temp.stat().st_size == expected_size, "truncated dependency")
                with temp.open("rb") as f:
                    require(
                        hashlib.file_digest(f, "sha256").hexdigest() == expected_digest, "digest mismatch"
                    )
                temp.rename(path)
        except HTTPError as e:
            raise RuntimeError(f"public dependency {path.name}, HTTP {e.code}") from None
        except URLError:
            raise RuntimeError(f"public dependency {path.name} unreachable") from None
    require(path.stat().st_size == expected_size and not path.is_symlink(), "unexpected file")
    with path.open("rb") as f:
        require(hashlib.file_digest(f, "sha256").hexdigest() == expected_digest, "changed dependency")
    print("Verified", path.name, expected_digest, flush=True)
    return path


def setup(mode):
    require(
        sys.platform == "linux" and os.uname().machine == "x86_64" and VERSION == "13741",
        "this helper targets the Ubuntu CPU runner",
    )
    folder = ROOT / "out/dependencies"
    binary = download(
        f"https://github.com/ggml-org/llama.cpp/releases/download/b{VERSION}/" + ARCHIVE,
        folder / ARCHIVE,
        24846340,
        DIST,
    )
    model = download(
        "https://registry.ollama.ai/v2/library/qwen3/blobs/sha256:" + MODEL,
        folder / "qwen3-0.6b.gguf",
        522640096,
        MODEL,
    )
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        target = Path(temp)
        with tarfile.open(binary) as tar:
            tar.extractall(target, filter="data")
        found = list(target.rglob("llama-completion"))
        require(len(found) == 1 and found[0].is_file(), "missing local runtime")
        os.environ.update(
            LLAMA_COMPLETION=str(found[0]), RB_GGUF=str(model), LD_LIBRARY_PATH=str(found[0].parent)
        )
        if mode in ("spatial", "refined"):
            from checks.spatial_replay import run as spatial

            spatial(folder.parent / mode, live=True, export=True, refined=mode == "refined")
            return
        if mode == "short-deck":
            from checks.agreement_eval import run as score_deck

            score_deck(folder.parent / "deck", live=True, export=True)
            return
        if mode == "unstable":
            from checks.unstable import run as remove_unstable

            remove_unstable(folder.parent / "unstable", live=True)
            return
        if mode == "fine":
            from checks.step_sensitivity import complete

            complete(folder.parent / "fine")
            return
        if mode == "replicate":
            from checks.portability import run as repeat

            repeat(folder.parent / "linux", live=True, export=True)
            return
        from checks.archive_coder import run

        run(folder.parent / "archive", live=True, export=True)


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser()
    cli.add_argument("--replicate", action="store_const", const="replicate", dest="mode")
    cli.add_argument("--spatial", action="store_const", const="spatial", dest="mode")
    cli.add_argument("--refined", action="store_const", const="refined", dest="mode")
    cli.add_argument("--short-deck", action="store_const", const="short-deck", dest="mode")
    cli.add_argument("--fine", action="store_const", const="fine", dest="mode")
    cli.add_argument("--unstable", action="store_const", const="unstable", dest="mode")
    setup(cli.parse_args().mode)
