"""Decode eight marked views and check the claimed early stop against the full motor log."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks.camera_bundle import CAMERAS, DEST, PROGRAMS, SCENES
from forge.cameras import PIN
from forge.io import digest, read, require
from forge.vision import decoder, frames, signals


def frame_count(clip):
    process = subprocess.run(
        [
            *decoder(),
            str(clip),
            "-map",
            "0:v:0",
            "-vf",
            "scale=8:8",
            "-pix_fmt",
            "gray",
            "-f",
            "rawvideo",
            "-",
        ],
        capture_output=True,
        timeout=60,
        check=True,
    )
    n, extra = divmod(len(process.stdout), 64)
    require(not extra and n > 0, "partial decode")
    return n


def verify():
    data = read(DEST / "results.json")
    require(digest(data) == PIN, "changed official record")
    for scene in SCENES:
        for key in PROGRAMS:
            row = data[scene][key]
            goal = row["plain_time_s"] if scene == "nominal" else row["reached_goal_s"]
            for view in CAMERAS:
                v = row["views"][view]
                clip = DEST / v["file"]
                decoded = signals(frames(clip))
                require(decoded["frames"] == v["motion"]["frames"], "changed sample count")
                require(
                    abs(decoded["active_fraction"] - v["motion"]["active_fraction"]) < 0.03,
                    "unexpected motion",
                )
                n = frame_count(clip)
                end = (n - 1) / 20 - 0.5
                if key == "first" and scene == "stress":
                    require(n == 72 and end < 3.13 and end < goal + 1, "early departure drift")
                    require(
                        not any("brake" in x for x in row["motor_program_log"]), "unexpected logged brake"
                    )
                else:
                    require(abs(end - goal - 5) < 0.055, "no full-duration record")
                    if scene == "stress":
                        require(
                            sum("brake" in e for e in row["motor_program_log"]) == 2, "expected both brakes"
                        )
                print(v["file"], n, round(end, 3), "seconds after GO")


if __name__ == "__main__":
    verify()
