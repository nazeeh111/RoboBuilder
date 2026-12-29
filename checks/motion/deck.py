"""Rerender the first program only, without consulting the counterfactual outcome bank."""

from __future__ import annotations

import argparse
from pathlib import Path

from checks.motion.records import emit
from checks.motion.render import capture
from checks.motion.rig import run
from checks.short_deck import cells
from forge.active import catalogue
from forge.io import ROOT, digest, require, save, sha
from forge.repair.surfaces import Drawing

STARTS = {
    117: "pair-96-8x24-d4",
    283: "pair-96-8x24-d2",
    419: "pair-96-8x24-p1",
    631: "pair-96-8x24-d2",
    809: "pair-112-8x24-d5",
}


def render(folder):
    require(not folder.exists(), "choose a fresh directory")
    menu, _ = catalogue(folder / "programs")
    cameras = {}
    for name, world in sorted(cells()[0].items()):
        key = STARTS[int(name.split("/")[1])]
        obstacle = Drawing("ramp", 352 + 1000 * world[2])
        _, poses = run(menu[key], obstacle, world[0], 0.0005, legacy=(name, world))
        path = folder / (name + "-SIM.mp4")
        obs = capture(path, obstacle, menu[key]["model"], poses)
        cameras[name] = {
            "start": key,
            "poses": poses,
            "decoded": list(obs.x),
            "flags": list(obs.flags),
            "landing_mm": obstacle.landing_mm,
            "video_sha256": sha(path),
        }
    return cameras


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "out/deck-cameras")
    opts = parser.parse_args()
    value = render(opts.out)
    save(opts.out / "cameras.json", value)
    emit("deck", value)
    print("CAMERA_DIGEST", digest(value))
