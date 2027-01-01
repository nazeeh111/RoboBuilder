"""Render the filed, paired simulation demonstration without fetching anything."""

from __future__ import annotations

import base64

import numpy as np

from checks.joint.cell import DIR, LOADS, task
from forge.io import ROOT, digest, encode, read, require
from forge.joint.evidence import predicted
from forge.joint.session import analyze, audit

HERE = ROOT / "study/joint"
APP = ROOT / "forge/joint"
FONTS = ROOT / "forge/viewer/fonts"


def data():
    filed = read(HERE / "cell.json")
    tests = {key: read(HERE / f"cell-{key}.json") for key in ("box", "mj")}
    require(
        all(t["programs"] == digest(filed) and t["engine"] == key for key, t in tests.items()),
        "evaluator ran different proposals",
    )
    d = {}

    def degrees(x):
        return np.rad2deg(x).round(5).tolist()

    for name, loads in LOADS.items():
        rig, z = task(name)
        s = analyze(rig, z)
        first = s.choose()
        arr = []
        prior = predicted(s.engine, rig, s.bank.models, z)
        for load in loads:
            answer = filed[name]["answers"][str(load)]
            decision = s.choose(reading=answer)
            decision, y = audit(s.engine, rig, s.bank, s.proposal, decision)
            p = decision.program(s.proposal)
            ref = filed[name]["programs"][str(load)]
            require(
                p
                and np.allclose(p.command, ref["setpoint_rad"], rtol=0, atol=1e-7)
                and encode(p.record()["eyes"]) == encode(ref["eyes"])
                and np.allclose(
                    (*p.gains, p.integral),
                    (ref["kp"], ref["kd"], ref.get("trim_per_s", 0)),
                    rtol=0,
                    atol=1e-7,
                ),
                "different filed program",
            )
            arr.append(
                {
                    "load": load,
                    "reading": answer,
                    "program": ref,
                    "cost": rig.price(p.eyes),
                    "active": list(decision.active),
                    "pred": degrees(y[0]),
                    **{k: v["results"][name][str(load)] for k, v in tests.items()},
                }
            )
        d[name] = {
            "task": read(DIR / f"{name}.json"),
            "observed": degrees(z.position),
            "goal": degrees(rig.profile()[0]),
            "prior": degrees(prior),
            "laws": s.bank.laws,
            "ask": first.inquiry,
            "trials": arr,
        }
    from checks.joint.twins import exhibit

    d["challenge"] = exhibit(d["press"])
    return d


def page(d):
    faces = []
    for name, file in (("Plex", "PlexSans.ttf"), ("Plex Mono", "PlexMono.ttf")):
        src = base64.b64encode((FONTS / file).read_bytes()).decode()
        faces.append(
            f"@font-face{{font-family:'{name}';src:url(data:font/ttf;base64,{src}) format('truetype');font-display:swap;}}"
        )
    html = (APP / "studio.html").read_text()
    css = (APP / "studio.css").read_text().replace("__FONTS__", "\n".join(faces))
    return (
        html.replace("__STYLE__", css)
        .replace("__SCRIPT__", (APP / "studio.js").read_text())
        .replace("__DATA__", encode(d).decode().replace("<", r"\u003c"))
    )


if __name__ == "__main__":
    from forge.io import save

    dst = ROOT / "out/studio"
    save(dst / "inputs.json", data())
    (dst / "index.html").write_text(page(read(dst / "inputs.json")))
