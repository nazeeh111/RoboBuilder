"""Adversarial check. Repeat the fixed-menu experiment with part-resolved contacts."""

from __future__ import annotations

import argparse
from pathlib import Path

from checks.motion.contact import geometry, refined
from checks.motion.decide import forecasts, tickets
from checks.motion.first import SEEDS, check, schedule, settings
from checks.motion.grade import committed
from checks.motion.records import emit
from checks.motion.render import capture
from checks.motion.rig import run
from forge.io import ROOT, digest, read, require, save, sha
from forge.repair.chassis import HERE
from forge.repair.isolated import isolate, version
from forge.repair.menu import catalogue


def record(folder, menu):
    contacts = read(HERE / "contacts.json")["primary"]
    clips = {}
    for name, key, draw, _, _ in schedule(menu):
        v = menu[key]
        poses = contacts[name]["parts_poses"]
        clip = folder / (name + "-SIM.mp4")
        obs = capture(clip, draw, v["model"], poses)
        clips[name] = {
            "start": key,
            "design_sha256": v["sha256"],
            "surface": draw.surface,
            "landing_mm": draw.landing_mm,
            "poses": poses,
            "decoded": list(obs.x),
            "flags": list(obs.flags),
            "video_sha256": sha(clip),
            "first_result": contacts[name]["parts"],
        }
    check(clips, menu)
    requests = tickets("new", clips)
    fit = read(HERE / "fit.json")
    banks = forecasts("new", menu)
    order = sorted(requests, key=lambda name: digest(requests[name]))
    answers = isolate(menu, banks, fit, [requests[k] for k in order])
    return {
        "source": digest(contacts),
        "pool": digest(menu),
        "code": version(),
        "models": digest(banks),
        "fit": digest(fit),
        "inputs": digest(requests),
        "proposals": dict(zip(order, answers, strict=True)),
        "clips": {k: {f: v[f] for f in ("decoded", "flags", "video_sha256")} for k, v in clips.items()},
    }


def reconstruction(clips, data, contacts):
    require(
        digest(contacts) == data["source"] and contacts.keys() == clips.keys() == data["clips"].keys(),
        "contact film mismatch",
    )
    return {
        k: {
            **v,
            **data["clips"][k],
            "poses": contacts[k]["parts_poses"],
            "first_result": contacts[k]["parts"],
        }
        for k, v in clips.items()
    }


def grade(menu):
    picks = committed("parts")
    record0 = committed("new")
    require(
        all(picks[k] == record0[k] for k in ("pool", "fit", "models", "code"))
        and picks["pool"] == digest(menu),
        "controller changed",
    )
    contacts = read(HERE / "contacts.json")
    clips = reconstruction(read(HERE / "first.json"), picks, contacts["primary"])
    check(clips, menu)
    require(digest(tickets("new", clips)) == picks["inputs"], "request drift")
    shapes = geometry(menu)
    result = {"primary": {}, "fine": {}, "picks": digest(picks)}
    for name, draw, c, placement, _ in settings():
        for mode, dt in [("primary", 0.001), ("fine", 0.0005)]:
            if mode == "fine" and int(name.split("/")[-1]) != SEEDS[0]:
                continue
            table = {}
            for key, v in sorted(menu.items()):
                score, p = run(
                    v,
                    draw,
                    c,
                    dt,
                    placement=placement,
                    transform=lambda xml, parts=shapes[v["chassis"]]: refined(xml, parts),
                )
                table[key] = score["reason"]
                trial = name + "/" + v["chassis"]
                if clips[trial]["start"] == key:
                    require(table[key] == contacts[mode][trial]["parts"], "changed first outcome")
                    if mode == "primary":
                        require(clips[trial]["poses"] == p, "changed motion")
            result[mode][name] = table
        if len(result["primary"]) % 12 == 0:
            print("RESCORED", len(result["primary"]), flush=True)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=("camera", "grade"))
    p.add_argument("--out", type=Path, default=ROOT / "out/contacts")
    a = p.parse_args()
    pool = catalogue("new")
    item = record(a.out / "clips", pool) if a.stage == "camera" else grade(pool)
    save(a.out / (a.stage + ".json"), item)
    emit("parts-" + a.stage, item)
