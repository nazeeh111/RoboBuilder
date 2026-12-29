"""Ablate only the reduced body's contact surface, holding its inertial model fixed."""

from __future__ import annotations

import argparse
import math
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from checks.motion.first import SEEDS, schedule
from checks.motion.records import emit
from checks.motion.rig import run
from checks.short_deck import cells
from checks.spatial import xyz
from forge.io import ROOT, STUDY, read, require, save, sha
from forge.repair.chassis import HERE
from forge.repair.menu import catalogue, design
from forge.repair.solids import dimensions, profile
from forge.repair.surfaces import Drawing
from forge.repair.wheels import AXLES, draft


def geometry(menu):
    solids = {}
    with tempfile.TemporaryDirectory() as tmp:
        for k, r in menu.items():
            if r["chassis"] in solids:
                continue
            writer = draft if k.split("-")[0] in AXLES else design
            _, p = writer(k, Path(tmp) / k)
            require(sha(p) == r["sha256"], "wrong geometry source")
            solids[r["chassis"]] = dimensions(p)
    return solids


def refined(xml, parts):
    root = ET.fromstring(xml)
    body = root.find("worldbody/body")
    hull = body.find("geom")
    require(hull.get("name") == "chassis", "missing frame proxy")
    hull.set("contype", "0")
    hull.set("conaffinity", "0")
    for i, s in enumerate(parts):
        size = s.radii
        attrs = {"name": s.name + "_" + str(i), "pos": xyz([v * 0.001 for v in s.center]), "mass": "0"}
        if s.cylinder:
            attrs.update(
                type="cylinder",
                quat=xyz([math.sqrt(0.5), math.sqrt(0.5), 0, 0]),
                size=xyz([size[0] * 0.001, size[1] * 0.001]),
            )
        else:
            attrs.update(type="box", size=xyz([v * 0.001 for v in size]))
        ET.SubElement(body, "geom", **attrs)
    return ET.tostring(root, encoding="unicode")


def check_inertia(before, after):
    import mujoco as mj

    a, b = mj.MjModel.from_xml_string(before), mj.MjModel.from_xml_string(after)
    for key in (
        "body_mass",
        "body_inertia",
        "body_ipos",
        "body_iquat",
        "dof_armature",
        "actuator_forcerange",
        "actuator_gainprm",
        "actuator_biasprm",
        "qpos0",
    ):
        require(
            np.allclose(getattr(a, key), getattr(b, key), rtol=0, atol=1e-12),
            "inertia or program drift: " + key,
        )
    require(b.ngeom > a.ngeom and b.geom("chassis").contype[0] == 0, "inactive contact replacement")


class Witness:
    """Find the most spatially separated load-bearing contact, once per sampled pose."""

    def __init__(self, parts):
        self.parts = parts
        self.best = None
        self.ticks = self.unsupported = 0

    def __call__(self, model, data, t):
        import mujoco as mj

        gid = model.geom("chassis").id
        body = model.body("frame").id
        observed = False
        empty = False
        for index, c in enumerate(data.contact):
            if gid not in c.geom or c.efc_address < 0:
                continue
            other = c.geom[0] if c.geom[1] == gid else c.geom[1]
            if model.geom_bodyid[other] != 0:
                continue
            force = np.empty(6)
            mj.mj_contactForce(model, data, index, force)
            if not math.isfinite(force[0]) or force[0] <= 0.001:
                continue
            observed = True
            p = (data.xmat[body].reshape(3, 3).T @ (c.pos - data.xpos[body])) * 1000.0
            gap, nearest = min((s.distance(p), s.name) for s in self.parts)
            if gap > 1:
                empty = True
            if self.best is None or gap > self.best["gap_mm"]:
                self.best = {
                    "gap_mm": round(gap, 4),
                    "nearest": nearest,
                    "time_s": round(t, 4),
                    "normal_n": round(float(force[0]), 4),
                    "surface": model.geom(other).name,
                    "local_mm": [round(float(v), 4) for v in p],
                }
        self.ticks += observed
        self.unsupported += empty


def experiment():
    seen = set()

    def pair(item, parts, draw, c, dt, kwargs):
        witness = Witness(parts)
        baseline, p0 = run(item, draw, c, dt, **kwargs, contact=witness)

        def rebuild(xml):
            new = refined(xml, parts)
            if item["chassis"] not in seen:
                check_inertia(xml, new)
                seen.add(item["chassis"])
            return new

        second, p1 = run(item, draw, c, dt, **kwargs, transform=rebuild)
        record = {
            "proxy": baseline["reason"],
            "parts": second["reason"],
            "contact_ticks": witness.ticks,
            "unsupported_ticks": witness.unsupported,
            "witness": witness.best,
        }
        return record, p0, p1

    result = {"older": {}, "primary": {}, "fine": {}, "dimensions": {}}
    columns = read(STUDY / "agreement/oracle.json")
    menu = catalogue("ridge")
    shape = geometry(menu)
    for name in ("deck02/283", "deck07/283"):
        world = cells()[0][name]
        drawing = Drawing("ramp", 352 + world[2] * 1000)
        result["older"][name] = {}
        for key in ("pair-96-8x24-d2", "pair-112-8x24-d3"):
            item = menu[key]
            r, p0, p1 = pair(
                item, shape[item["chassis"]], drawing, world[0], 0.0005, {"legacy": (name, world)}
            )
            require(
                r["proxy"] == columns[name][key]["reason"]
                and [p[0] for p in p0] == columns[name][key]["track_px"][: len(p0)],
                "old trial drift",
            )
            result["older"][name][key] = {**r, "parts_poses": p1}
    clips = read(HERE / "first.json")
    menu = catalogue("new")
    shape = geometry(menu)
    for name, key, draw, c, placement in schedule(menu):
        v = menu[key]
        parts = shape[v["chassis"]]
        result["dimensions"][v["chassis"]] = profile(parts, v["model"]["height"] * 1000)
        r, p0, p1 = pair(v, parts, draw, c, 0.001, {"placement": placement})
        require(
            clips[name]["poses"] == p0 and clips[name]["first_result"] == r["proxy"],
            "different first attempt",
        )
        r["parts_poses"] = p1
        result["primary"][name] = r
        if int(name.split("/")[2]) == SEEDS[0]:
            result["fine"][name] = pair(v, parts, draw, c, 0.0005, {"placement": placement})[0]
        if len(result["primary"]) % 36 == 0:
            print("CONTACT", len(result["primary"]), flush=True)
    require(len(seen) == 5, "not every inertia check ran")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "out/contact-motion.json")
    opt = parser.parse_args()
    value = experiment()
    save(opt.out, value)
    emit("contacts", value)
