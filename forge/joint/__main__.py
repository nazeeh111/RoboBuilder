"""Offline, dry mechanism and position-control co-design."""

import argparse
import csv
from pathlib import Path
from subprocess import SubprocessError

from .package import build, verify


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(required=True, dest="action")
    b = sub.add_parser("design", help="analyze one attempted motion and prepare a dry decision")
    b.add_argument("task", type=Path)
    sources = b.add_mutually_exclusive_group(required=True)
    sources.add_argument("--trace", type=Path, help="t_s,command_deg,angle_deg at 100 Hz")
    sources.add_argument("--video", type=Path, help="stationary side camera MP4")
    b.add_argument("--camera", type=Path, help="fixed pivot/feature calibration")
    b.add_argument(
        "--commands",
        type=Path,
        help="JSON array of logged position setpoints in degrees. Default uses task profile",
    )
    b.add_argument("--threads", type=int, default=1, help="1–16 native workers")
    b.add_argument("--noise", type=float, help="estimated angular noise, in degrees")
    b.add_argument(
        "--rate-tolerance",
        type=float,
        default=7.0,
        help="allow this percent extra spring stiffness when checking maximum force (default 7)",
    )
    reply = b.add_mutually_exclusive_group()
    reply.add_argument("--gauge", nargs=2, type=float, metavar=("DEG", "NM"))
    reply.add_argument("--extra", type=Path, help="additional requested angle trace")
    reply.add_argument(
        "--no-query", action="store_true", help="require one common proposal without another reading"
    )
    b.add_argument("--out", type=Path, required=True)
    b.add_argument("--zip", type=Path)
    v = sub.add_parser("verify", help="check all files and reproduce the choice from the measurements")
    v.add_argument("folder", type=Path)
    a = p.parse_args()
    try:
        if a.action == "verify":
            verify(a.folder)
        else:
            build(a)
    except (
        OSError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        OverflowError,
        SubprocessError,
        csv.Error,
    ) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
