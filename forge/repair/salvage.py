"""Plan a repair on a supplied side drawing. Initial failures may be unqualified.
Every candidate output must independently pass the original gate.
"""

from __future__ import annotations

import math
from statistics import median

from forge.io import require
from forge.repair.geometry import choose, sweep
from forge.repair.policy import duration, stopped
from forge.repair.video import HORIZON, summarize

METHODS = ("direct", "timing", "wheels", "contact", "clearance")


def repair(key, obs, draw, menu, sections, method="clearance"):
    require(key in menu and method in METHODS, "unexpected board query")
    first = menu[key]
    if obs.flags or len(obs.x) < 10:
        return stopped("Recover a continuous view from GO.")
    frame, size, _ = key.split("-")
    small = size == "small"
    start = first["model"]
    target = frame + "-large"
    xs = [5 * x for x in obs.x]
    if abs(xs[0] + first["gap"] + start["front"] * 1000) > 24:
        return stopped("The start disagrees with the drawing. Check scale, direction and GO.")
    summary = summarize(obs, draw, start)
    info = {"motion": summary}
    if len(xs) < HORIZON and summary["cue"] != "long":
        return stopped("The end of the failed run is missing.", **info)
    options = sorted(
        (k for k, r in menu.items() if k != key and r["chassis"] == target and r["approved"]),
        key=lambda k: (duration(menu[k]), k),
    )
    if not options:
        return stopped(
            "No replacement with a three-run reference pass fits this stock. Include four 32020c01 wheels.",
            **info,
        )
    if method == "timing" and small:
        return stopped("No schedule for these smaller wheels passed the reference ramp.", **info)
    if method == "contact" and small:
        pool = {k: menu[k] for k in [key, *options]}
        return choose(key, obs, draw, pool, sections, "clearance")
    if method == "direct":
        base = duration(first) * start["radius"] / menu[options[0]]["model"]["radius"]
        later = summary["cue"] != "long"
        selected = [k for k in options if (duration(menu[k]) > base if later else duration(menu[k]) < base)]
        best = min(selected or options, key=lambda k: (abs(duration(menu[k]) - base), k))
        return {
            "chosen": best,
            "action": "rebuild" if small else "patch",
            "why": "Adjacent duration after scaling for tyre radius.",
            **info,
        }
    before = sweep(draw, sections[first["chassis"]])
    after = sweep(draw, sections[target])
    i_end = min(len(xs) - 1, math.floor(8 * (first["brake"] - 0.1)))
    locked = any(
        abs(xs[i] - xs[i - 4]) <= 15 and abs(xs[i] - before["center_mm"]) <= 65 for i in range(4, i_end + 1)
    )
    info.update(before=before, larger=after, blocked_under_power=locked)
    # Compare distance per full-level second. All new programs have constant drive then brake.
    start_speed = median((xs[i] - xs[0]) * 8 / i for i in (3, 4, 5))
    if start_speed < 55:
        return stopped(
            "The approach is too slow to infer braking. Check the camera scale and drive coupling.", **info
        )
    scale = (first["program"][0]["level"] / 7) ** 0.87411069
    # If the recording ends at the edge, cap the observation time at the last visible frame.
    end = min((len(xs) - 1) / 8, first["brake"] + 0.06)
    travel_rate = (max(xs) - xs[0]) / end
    speed = (start_speed if locked else 0.8 * travel_rate + 0.2 * start_speed) / scale

    def score(k):
        v = menu[k]
        m = v["model"]
        left = draw.goal + 1000 * m["back"]
        right = draw.edge - 1000 * m["front"]
        aim = left + 0.45 * (right - left)
        rate = speed * m["radius"] / start["radius"]
        drive = duration(v) * (1 + 0.06 / v["brake"])
        estimate = rate * drive - 1000 * m["front"] - v["gap"]
        return (abs(estimate - aim), k, estimate, left, right)

    _, best, station, left, right = min(map(score, options))
    info.update(
        run_in_mm_s=round(speed, 3),
        landing_estimate_mm=round(station, 2),
        landing_window_mm=[round(left, 2), round(right, 2)],
    )
    if method == "clearance" and small:
        if after["gap_mm"] < 1 and locked:
            return stopped(
                "The stall sits at a possible contact. Even the larger wheel set lacks 1 mm clearance. Measure the underside first.",
                **info,
            )
        if not left - 15 <= station <= right + 15:
            return stopped(
                "No checked wheel program targets the landing within 15 mm. Keep the current frame and measure the approach speed again.",
                **info,
            )
    if small:
        why = "Only the larger wheel set passed the reference ramp. Exchange all four complete wheels and use the indicated timing."
        if locked and before["gap_mm"] < -0.5:
            why = "The powered stall is near a predicted interference. The four-wheel change has a qualified timing program."
    else:
        why = "Keep the large wheels. Use the checked time nearest the predicted stopping target."
    return {"action": "rebuild" if small else "patch", "why": why, "chosen": best, **info}
