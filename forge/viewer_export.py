"""Pack actual upstream meshes and build records in a single offline assembly manual."""

from __future__ import annotations

from base64 import b64encode
import json

import numpy as np

from robobuilder.core.design import Design, place

from .io import ROOT, read, require
from .package import wire_text

VIEWER = ROOT / "forge/viewer"


def encoded(data):
    return b64encode(data).decode("ascii")


def mesh(pid):
    file = ROOT / "robobuilder/sim/geom" / (pid + ".npz")
    if pid.startswith("p3d_"):
        from .printable import PART, WHEEL

        require(pid == WHEEL, "unknown printed mesh")
        file = PART / (pid + ".npz")
    with np.load(file, allow_pickle=False) as z:
        positions = np.rint(100 * z["p"])
        require(
            np.abs(positions).max() <= 32767 and z["i"].max() < 65536 and z["i"].max() < len(positions),
            f"unsupported visual geometry for {pid}",
        )
        colors = z["v"] if "v" in z else np.full_like(positions, 140)
        return {
            "vertices": encoded(positions.astype("<i2").tobytes()),
            "triangles": encoded(z["i"].astype("<u2").tobytes()),
            "colors": encoded(colors.astype("u1").tobytes()),
        }


def html(meta, path, items, steps, report, verdict, stress, course, trajectory):
    models = place(Design.load(str(path)))
    design = read(path)
    instances = []
    geometry = {}
    for part in design["parts"]:
        pid = part["part"]
        if pid not in geometry:
            geometry[pid] = mesh(pid)
        placed = models[part["name"]]
        instances.append(
            {
                "id": pid,
                "name": part["name"],
                "xyz": placed.p.tolist(),
                "R": placed.R.flatten().round(8).tolist(),
                "kind": placed.bp.kind,
                "yaw": part.get("yaw_deg", 0),
                "spin": part.get("spin_deg", 0),
            }
        )
    routes = []
    if design.get("chains"):
        from .routes import diagram

        routes = diagram(Design.load(str(path)), models)
        for route in routes:
            geometry["chain/" + route["name"]] = route.pop("geometry")
    payload = {
        "routes": routes,
        "trajectories": trajectory,
        "meta": meta,
        "inventory": items,
        "steps": steps,
        "parts": instances,
        "hardware": geometry,
        "report": report,
        "verdict": verdict,
        "stress": stress,
        "course": course["description"],
        "wires": wire_text(report["schedule"]),
    }
    raw = json.dumps(payload, allow_nan=False, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    out = (VIEWER / "manual.html").read_text()
    for key, file in (("SANS", "PlexSans.ttf"), ("MONO", "PlexMono.ttf")):
        out = out.replace("@" + key + "@", encoded((VIEWER / "fonts" / file).read_bytes()))
    out = out.replace("@LICENSE@", (VIEWER / "fonts/OFL.txt").read_text())
    for name in ("manual.css", "render.js", "trajectory.js", "manual.js"):
        out = out.replace("@" + name + "@", (VIEWER / name).read_text())
    return out.replace("@BUILD@", raw)
