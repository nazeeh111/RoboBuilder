"""Exercise the same FFmpeg path as field trials on a known moving red calibration target.

No field outcome is assigned. The synthetic fixture is disposable and the
separate fresh gallery replay in checks/release.py tests real footage.
"""

from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge.io import ROOT, read, require
from forge.tracker import red_track, timing
from forge.loop import feedback, trial_contract, _check_trial


def fixture(folder):
    path = folder / "fiducial.mp4"
    exe = os.environ.get("RB_ENCODER") or shutil.which("ffmpeg")
    if not exe:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    rgb = np.full((24, 180, 320, 3), 222, dtype=np.uint8)
    for index, a in enumerate(rgb):
        centre = 40 + index * 10
        a[68:102, centre - 26 : centre + 26] = 42
        a[80:91, centre - 5 : centre + 6] = (245, 15, 8)
    subprocess.run(
        [
            exe,
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-s",
            "320x180",
            "-r",
            "8",
            "-pix_fmt",
            "rgb24",
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ],
        input=rgb.tobytes(),
        check=True,
    )
    return path


def main(package):
    with tempfile.TemporaryDirectory() as folder:
        clip = fixture(Path(folder))
        calibration = {"go_s": 0, "x_200_fraction": 0.49, "direction": "right"}
        track = red_track(clip)
        answer = timing(track, calibration)
        require(len(track) == 24 and answer["approach_frame"] == 12, "missing known 1.5 second event")
        swapped = timing(track, {**calibration, "direction": "left"})
        require(bool(swapped["flags"]) and swapped["approach_frame"] is None, "wrong view trusted")
        record = trial_contract(package, clip)
        record["trial_id"] = "calibration-target-only"
        result = feedback(
            package,
            clip,
            record,
            read(ROOT / "examples/task.json"),
            Path(folder) / "result",
            calibration=calibration,
        )
        require(
            result["action"] == "measure" and not result["trial"]["new_capture"],
            "calibration target counted as an experiment",
        )
        for k in ("course_sha256", "clip_sha256", "design_sha256"):
            try:
                _check_trial(package, clip, {**record, k: "different"})
            except ValueError:
                pass
            else:
                raise ValueError("unmatched data accepted")
        print("Measurement-only fixture matched frame 12 and rejected drift and wrong direction.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
