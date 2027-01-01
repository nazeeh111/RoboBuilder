"""Nominate a probe from first-build observations alone. No score or second mechanism is in scope."""

from math import hypot, isfinite

# Each tuple is (supply scaling, axle friction scaling, cable tension scaling).
GRID = {
    "released": (1, 1, 1),
    "supply80": (0.8, 1, 1),
    "axle2": (1, 2, 1),
    "cord60": (1, 1, 0.6),
    "supply60": (0.6, 1, 1),
    "axle4": (1, 4, 1),
    "both": (0.8, 2, 1),
}
CHECKS = ("plain", "offset", "late")
LIMIT = 0.5


def motion(traces, error=2):
    """Project to screen x only. Propagate bounded point uncertainty, without a probability model."""
    if type(traces) is not dict or traces.keys() != {"original", "search"} or error not in (0, 1, 2, 3, 4):
        raise ValueError("use the two image tracks and an integer pixel allowance")
    if any(len(v) > 84 for v in traces.values()) or len({len(v) for v in traces.values()}) != 1:
        raise ValueError("measure one common seven-second clip at 12 Hz")
    n = len(traces["original"])
    lower = 0
    upper = 0
    samples = []
    for i in range(n):
        pairs = [t[i] for t in traces.values()]
        if any(p is None for p in pairs):
            samples.append(None)
            continue
        for pair in pairs:
            if (
                type(pair) is not list
                or len(pair) != 2
                or not all(
                    type(p) is list
                    and len(p) == 2
                    and all(type(v) in (float, int) and isfinite(v) for v in p)
                    and 0 <= p[0] < 480
                    and 0 <= p[1] < 270
                    for p in pair
                )
            ):
                raise ValueError("malformed image reading")
        if max(hypot(x - u, y - v) for (x, y), (u, v) in zip(*pairs, strict=True)) > 4:
            samples.append(None)
            continue
        if i == 0:
            if pairs[0] != pairs[1]:
                raise ValueError("readers need the same starting pair")
            (x, y), (u, v) = pairs[0]
            start = (x + u) / 2
            span = hypot(x - u, y - v)
            if span < 18:
                raise ValueError("the reference points are too close")
        elif samples[0] is None:
            samples.append(None)
            continue
        values = [abs((p[0][0] + p[1][0]) / 2 - start) for p in pairs]
        # A midpoint can move by at most error in horizontal coordinates at each time.
        # The initial segment length may be off by twice the Euclidean point allowance.
        lo = max(0, min(values) - 2 * error) / (span + 2 * hypot(error, error))
        hi = (max(values) + 2 * error) / (span - 2 * hypot(error, error)) if i else 0
        lower = max(lo, lower)
        upper = max(hi, upper)
        samples.append([round(lo, 6), round(hi, 6)])
    gaps = [i for i, v in enumerate(samples) if v is None]
    complete = n == 84 and not gaps
    return {
        "frames": n,
        "error_px": error,
        "gaps": gaps,
        "envelope": samples,
        "peak_range": [round(lower, 6), round(upper, 6)] if complete else None,
        "small_motion": upper <= LIMIT if complete else None,
    }


def nominate(observation, predictions):
    """Retain an adverse probe even when a model cannot explain what the operator saw."""
    if set(observation) != {"failed", "small_motion"} or observation["failed"] is not True:
        raise ValueError("only a verified first failure is supported")
    measured = observation["small_motion"]
    if measured is not None and type(measured) is not bool:
        raise ValueError("use a bounded movement check or null")
    if set(predictions) != GRID.keys():
        raise ValueError("incomplete model set")
    options, excluded = {}, []
    for name in GRID:
        panel = predictions[name]
        if set(panel) != set(CHECKS):
            raise ValueError("incomplete checks")
        if any(set(t) != {"crossed", "valid", "travel"} for t in panel.values()):
            raise ValueError("unexpected information in a candidate")
        if not all(
            t["valid"] is True
            and type(t["crossed"]) is bool
            and type(t["travel"]) in (int, float)
            and isfinite(t["travel"])
            and t["travel"] >= 0
            for t in panel.values()
        ):
            excluded.append(name)
            continue
        options[name] = {
            "crossings": sum(t["crossed"] for t in panel.values()),
            "worst_travel": max(t["travel"] for t in panel.values()),
        }
    fits = [
        k
        for k, v in options.items()
        if measured is True and v["crossings"] == 0 and v["worst_travel"] <= LIMIT
    ]
    changes = [k for k in options if k != "released"]
    probe = (
        fits[0]
        if fits
        else min(changes, key=lambda k: (options[k]["crossings"], options[k]["worst_travel"]), default=None)
    )
    return {
        "probe": probe,
        "fits": fits,
        "model_status": "compatible" if fits else "stress only",
        "original": options,
        "excluded": excluded,
        "install": False,
    }
