"""Post-study design reuse on all courses. Kept separate from blinded experiments.

Use the released blueprints as a source of mechanisms. Reject exact known
field failures, enforce the user's physical stock and current fabrication
rules, compile the motor timeline and submit the exact output to the judge.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil

from robobuilder import courses, real
from robobuilder.core.design import Design

from .design import bill, check_input, inspect
from .evidence import REF
from .io import ROOT, STUDY, read, require, save, sha
from .package import bundle, exact_verdict


@dataclass(frozen=True)
class Mechanism:
    source: str
    family: str = "catalog"

    @property
    def key(self):
        return self.source


def seed_pool(request, with_print=False):
    """No import from the library into the study. This is for a builder after evaluation."""
    t = check_input(request)
    name = courses.task_id(t["bench"], t["level"])
    failed = {
        row["design_sha256"]
        for group in ("development", "reserved")
        for row in read(STUDY / f"{group}.json")["cases"]
        if row.get("crossed") is False
    }
    table = read(REF / "results.json")
    pool = []
    seen = set()
    for agent, group in table["agents"].items():
        task = group["tasks"][name]
        for phase in ("cross", "print", "light_design", "fast_design"):
            rec = task.get(phase)
            if rec is None:
                continue
            path = REF / rec["design"]
            require(path.resolve().is_relative_to(REF.resolve()), "invalid reference path")
            ident = sha(path)
            if ident in seen:
                continue
            seen.add(ident)
            key = f"{agent}-{phase}"
            row = {
                "key": key,
                "parent": rec["design"],
                "sha256": ident,
                "pieces": rec["pieces"],
                "nominal_mass_g": rec["mass_g"],
                "recorded_s": rec["time_s"],
                "printed": bool(rec["printed_parts"]),
            }
            reason = None
            if key in t["exclude"] or ident in t["exclude"]:
                reason = "explicitly excluded"
            elif ident in failed:
                reason = "observed false pass of this program"
            elif row["printed"]:
                from .printable import DESIGN

                if not with_print or path != DESIGN:
                    reason = "unsupported printed part or no printer"
            if not reason:
                raw = read(path)
                if any(p["part"] == "12787c01" for p in raw["parts"]):
                    reason = "spring launch has no IR stop"
                elif (
                    raw.get("treads") or raw.get("racks") or raw.get("cv_joints") or raw.get("differentials")
                ):
                    reason = "additional assembly procedure required"
                elif not all(
                    (ROOT / "robobuilder/sim/geom" / (p["part"] + ".npz")).exists()
                    or p["part"].startswith("p3d_")
                    for p in raw["parts"]
                ):
                    reason = "incomplete placement meshes"
                elif rec["mass_g"] > t["max_mass_g"] or rec["pieces"] > t["max_parts"]:
                    reason = "mass or piece ceiling"
                if not reason:
                    if row["printed"]:
                        from .printable import register

                        register()
                    used = bill(Design.load(str(path)))
                    shortage = {
                        p: v - t["inventory"].get(p, 0)
                        for p, v in used.items()
                        if not p.startswith("p3d_") and v > t["inventory"].get(p, 0)
                    }
                    if shortage:
                        reason = "shortage"
                        row["missing"] = shortage
            row["excluded"] = reason
            pool.append(row)
    field = {"light": "nominal_mass_g", "fast": "recorded_s", "robust": "pieces"}[t["objective"]]
    return sorted(pool, key=lambda r: (bool(r["excluded"]), r[field], r["key"]))


def absolute_program(source, course, t_cross):
    """Materialize 'after' and default commands; append a brake only if absent."""
    d = read(source)
    p = d.get("motor_program") or [{"t": 0, "motor": "all", "level": 7}]
    events = real.run_program(p, course["time_limit_s"])
    require(len(events) == len(p), "unreachable event in source")
    timeline = [{k: ev[k] for k in ("t", "motor", "level")} for ev in events]
    if timeline[-1]["level"] != "brake":
        timeline.append(
            {"t": round(max(timeline[-1]["t"] + 0.20, t_cross + 0.25), 2), "motor": "all", "level": "brake"}
        )
    return timeline


def rollout(request, folder, *, with_print=False, screen_only=False, rerun=False):
    """Search under an explicit candidate ceiling. Keep every rejection for inspection."""
    task = check_input(request)
    folder = Path(folder)
    require(not folder.exists() or not any(folder.iterdir()), "choose an empty experiment folder")
    folder.mkdir(parents=True, exist_ok=True)
    items = seed_pool(task, with_print)
    course = courses.task(task["bench"], task["level"])
    trial = {
        "task": task,
        "scope": "library-assisted deployment only",
        "candidates": items,
        "tested": [],
        "selection": None,
    }
    save(folder / "search.json", trial)
    for scale in (1.0, 0.94, 1.06):
        for item in items:
            if len(trial["tested"]) >= task["budget"]:
                return trial
            if item["excluded"] or (item["printed"] and scale != 1):
                continue
            parent = REF / item["parent"]
            name = f"{item['key']}-{round(scale * 100)}"
            path = folder / "proposals" / (name + ".json")
            path.parent.mkdir(exist_ok=True)
            attempt = {
                "name": name,
                "source": item["parent"],
                "parent_sha256": item["sha256"],
                "time_scale": scale,
            }
            trial["tested"].append(attempt)
            try:
                d = read(parent)
                cmd = absolute_program(parent, course, item["recorded_s"])
                for event in cmd:
                    event["t"] = round(event["t"] * scale, 2)
                if d.get("motor_program") == cmd:
                    shutil.copyfile(parent, path)
                else:
                    d["motor_program"] = cmd
                    save(path, d)
                attempt["design_sha256"] = sha(path)
                mechanical = inspect(path, task)
                attempt["mechanical"] = mechanical
                require(mechanical["ok"], "inventory, assembly or control rejected")
                if screen_only:
                    continue
                verdict = exact_verdict(path, task, rerun=rerun)
                attempt["verdict"] = verdict
                if not verdict["passed"]:
                    continue
                model = Mechanism(item["parent"], "star" if item["printed"] else "catalog")
                meta = bundle(path, task, model, folder / "package", key=name, verdict=verdict)
                trial["selection"] = meta
                return trial
            except (KeyError, ValueError) as exc:
                attempt["rejected"] = str(exc)
                if (folder / "package").exists():
                    raise
            finally:
                save(folder / "search.json", trial)
    return trial
