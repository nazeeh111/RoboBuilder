"""Profile real end-to-end choices on the current CPU after one compiler warmup."""

from __future__ import annotations

import time
from statistics import median

from checks.joint.cell import task
from forge.io import digest, require
from forge.joint.challenge import check
from forge.joint.evidence import explain
from forge.joint.rating import protect
from forge.joint.rescue import revise
from forge.joint.session import Engine, analyze


def run(threads):
    r, z = task("press")
    e = Engine(threads)
    start = time.perf_counter()
    s = analyze(r, z, engine=e)
    fitted = time.perf_counter()
    d = s.choose(reading={"angle_deg": 65.0, "Nm": 0.085714})
    fits = explain(e, r, [z])
    checked = check(s, d, fits=fits)
    decision = protect(s, revise(s, checked, fits=fits), 7.0, fits=fits).decision
    result = digest(decision.program(s.proposal).record())
    return result, e.runs, fitted - start, time.perf_counter() - start


if __name__ == "__main__":
    ref, count, *_ = run(1)
    for threads in (1, 4):
        times = [run(threads) for i in range(3)]
        require(all((k, n) == (ref, count) for k, n, *_ in times), "changed result")
        print(
            f"Verified {threads} threads · {count} runs · median initial search {median(t[2] for t in times):.3f} s · through release {median(t[3] for t in times):.3f} s"
        )
