"""Recognize an exact existing first build. Closely related designs are never silently substituted."""

from __future__ import annotations

from pathlib import Path

from forge.io import read, require, sha
from forge.repair.engine import library
from forge.repair.kit import scope


def recognize(path):
    if Path(path).is_dir():
        path = Path(path) / "design.json"
    identity = sha(path)
    # Schema hints avoid constructing unrelated catalogues in the common case.
    design = read(path)
    require(isinstance(design, dict), "provide a design.json from the starting assembly")
    prefix = str(design.get("name", "")).split("-")[0]
    try:
        hint = scope(prefix)
    except ValueError:
        hint = "ridge"
    for g in dict.fromkeys([hint, "ridge", "new", "compact", "field", "wheel"]):
        options = library(g)[0]
        found = [k for k, v in options.items() if v["sha256"] == identity]
        if found:
            require(len(found) == 1, "ambiguous design digest")
            return found[0]
    raise ValueError(
        "No exact match among the supported starting designs. Check the original hardware, commands and gap. No change issued."
    )


def bind(path, setup):
    require(isinstance(setup, dict), "provide a recording setup file")
    first = recognize(path)
    require(setup.get("first", first) == first, "the starting program and the supplied design differ")
    return {**setup, "first": first}
