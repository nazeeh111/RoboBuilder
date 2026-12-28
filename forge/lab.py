"""End-to-end demonstration on the C++ test rig. No trial records or physical labels."""

from __future__ import annotations

from dataclasses import asdict
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np

from .active import chassis
from .design import check_input
from .io import ROOT, read, require, save, sha
from .package import PLANS, motor_test, named_spec, verify
from .physics import Conditions, record, simulate, terrain
from .search import projected
from .tracker import red_track, timing

MARK = "RoboBuilder synthetic test fixture v1"
CASES = {
    "overrun": Conditions(power=1.11, delay=0.10),
    "weak": Conditions(power=0.82),
    "load": Conditions(grip=0.94, power=0.82, delay=0.02),
    "slip": Conditions(grip=0.64),
    "nominal": Conditions(),
}
# 200 px/m. World x=0 is the foot of the ramp. No film or hardware involved.
STRIPE = {"go_s": 0, "direction": "right", "x_200_fraction": 100 / 320}
LABEL = {
    "S": ("111", "100", "111", "001", "111"),
    "I": ("111", "010", "010", "010", "111"),
    "M": ("101", "111", "111", "101", "101"),
}


def camera(trajectory, item):
    """Render an uncut, watermarked 8 Hz side view with one calibrated centre fiducial."""
    if not trajectory:
        raise ValueError("no synthetic trace")
    grid = np.zeros((180, 320, 3), dtype=np.uint8)
    grid[:] = (239, 244, 246)
    grid[:20] = (22, 53, 65)
    for i, name in enumerate("SIM"):
        for row, columns in enumerate(LABEL[name]):
            for j, on in enumerate(columns):
                if on == "1":
                    x = 7 + i * 9 + j * 2
                    grid[5 + row * 2 : 7 + row * 2, x : x + 2] = 255
    grid[28:153, 99:101] = (115, 150, 169)
    for a, b, c, d, *_ in item["course"][1]:
        u = np.linspace(0, 1, max(2, math.ceil(math.hypot(c - a, d - b) * 400)))
        ix = np.rint(60 + 200 * (a + (c - a) * u)).astype(int)
        iz = np.rint(144 - 200 * (b + (d - b) * u)).astype(int)
        for dh in range(4):
            grid[(iz + dh).clip(0, 179), ix.clip(0, 319)] = (62, 79, 85)
    m = item["model"]
    rows, cols = np.mgrid[:180, :320]
    for i in range(1 + int((len(trajectory) - 1) * 0.020 / 0.125)):
        rec = trajectory[round(i * 0.125 / 0.020)]
        x, z, theta = rec["x_m"], rec["z_m"], rec["pitch_rad"]
        u, v = 60 + 200 * x, 144 - 200 * z
        cs, sn = math.cos(theta), math.sin(theta)
        dx = (cols - u) * cs - (rows - v) * sn
        dz = (cols - u) * sn + (rows - v) * cs
        frame = grid.copy()
        left = -200 * m["base"] * m["front_weight"]
        right = left + 200 * m["base"]
        base = 200 * (m["height"] - m["radius"])
        frame[(dx >= left - 2) & (dx <= right + 2) & (dz >= -10) & (dz <= base)] = (25, 103, 119)
        for axle in (left, right):
            a = (dx - axle) ** 2 + (dz - base) ** 2
            frame[a <= (m["radius"] * 200) ** 2] = (34, 44, 50)
            frame[a <= (m["radius"] * 100) ** 2] = (174, 203, 208)
        # A separate radial stripe shows the command level without contaminating the red marker.
        frame[7:13, 49 : 49 + int(abs(rec["command"])) * 7] = (103, 207, 215)
        frame[(cols - round(u)) ** 2 + (rows - round(v)) ** 2 <= 16] = (251, 13, 14)
        yield frame


def encode(path, frames):
    exe = os.environ.get("RB_ENCODER") or shutil.which("ffmpeg")
    if not exe:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        exe,
        "-v",
        "error",
        "-nostdin",
        "-n",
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
        "-threads",
        "1",
        "-preset",
        "fast",
        "-crf",
        "12",
        "-pix_fmt",
        "yuv420p",
        "-an",
        "-metadata",
        "comment=" + MARK,
        "-movflags",
        "+faststart",
        str(path),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as child:
        try:
            for frame in frames:
                child.stdin.write(frame.tobytes())
        finally:
            child.stdin.close()
    require(child.returncode == 0 and MARK.encode() in path.read_bytes(), "failed to encode marked fixture")


def run_camera(package, scene, folder):
    """The trial judge reports success/stop and tip. The policy never sees the latent state."""
    path = package / "design.json"
    meta = verify(package)
    sim = read(package / "checks.json")["judge"]
    with tempfile.TemporaryDirectory() as scratch:
        b, material = named_spec(meta["variant"], scratch)
        require(sha(material) == meta["design_sha256"], "wrong simulator target")
    d = read(path)
    model = projected(path, b)
    course = terrain("ramp", 1, model, d.get("start_gap_mm"))
    result = simulate([record(model, course, d["motor_program"], scene, trace=True)])[0]
    require(result["reason"] != "underresolved", "refine the projection")
    trace = result.pop("trace")
    clip = folder.parent / (folder.name + "-SIM.mp4")
    encode(clip, camera(trace, {"model": model, "course": course}))
    points = red_track(clip)
    track = timing(points, STRIPE)
    last = [(p[0] - 60) / 200 for p in points if p]
    goal = course[0][1] + model["back"]
    tag = None
    if result["passed"]:
        tag = "pass"
    elif result["reason"] == "tip":
        tag = "tip"
    elif last:
        tag = "long" if max(last) > goal + 0.05 else "short" if max(last) > goal - 0.12 else "blocked"
    visible = {"camera": tag, "approach_frame": track["approach_frame"]}
    return {
        "variant": meta["variant"],
        "design_sha256": sha(path),
        "official_time_s": sim["plain"]["time_s"],
        "official_pass": sim["passed"],
        "synthetic": True,
        "physical_pass": None,
        "clip_sha256": sha(clip),
        "frames": len(points),
        "path": points,
        "folder": folder.name,
        "video": clip.name,
        "program": read(package / "program.json")["ir"],
        "tracker": track,
        "cue": visible,
        "projection": result,
    }


def choose(controls, bank, first, cue, read_sensor, *, agreement=False, measure=True):
    """Allow one reading and one possible follow-up. No private oracle arguments reach the policy."""
    from .loop import guarded_action

    observation = {**cue, "motor_scale": None, "grip": None}
    first_answer = guarded_action(controls, bank, first, observation, agreement=agreement, measure=measure)
    history = [first_answer]
    reading = None
    if first_answer["action"] == "measure":
        key = first_answer["decision"].get("request")
        if key in ("grip", "speed"):
            value = read_sensor(key)
            reading = {"sensor": key, "value": value, "synthetic": True}
            observation["grip" if key == "grip" else "motor_scale"] = value
            history.append(
                guarded_action(controls, bank, first, observation, agreement=agreement, measure=measure)
            )
    return history, reading


def pick(options, objective):
    require(options, "no recorded candidate satisfies this parts bin and task")

    def order(k):
        item = options[k]
        robust = -item["stress_passes"]
        speed = item["nominal_s"]
        mass = item["mass_g"]
        return {
            "fast": (speed, robust, mass, k),
            "light": (mass, robust, speed, k),
            "robust": (robust, mass, speed, k),
        }[objective]

    return min(options, key=order)


def run(out, scene="overrun", variant="auto", task_path=None, *, agreement=False, measure=True):
    from .loop import feasible, materialize

    out = Path(out)
    require(not out.exists() or not any(out.iterdir()), "choose an empty lab directory")
    task = check_input(read(task_path or ROOT / "examples/task.json"))
    require((task["bench"], task["level"]) == ("ramp", 1), "the lab is limited to ramp level one")
    out.mkdir(parents=True, exist_ok=True)
    physical_model = CASES[scene]
    first = out / "first"
    save(out / "inventory.json", task["inventory"])
    proposals, bank = feasible(task, out)
    name = pick(proposals, task["objective"]) if variant == "auto" else PLANS[variant]
    require(name in proposals, "the requested starting program is unavailable under this task")
    allowed = {k: v["sha256"] for k, v in proposals.items()}
    save(
        out / "selection.json",
        {"objective": task["objective"], "variant": variant, "selected": name, "eligible": proposals},
    )
    initial = {"variant": name}
    stress = {
        "passes": proposals[name]["stress_passes"],
        "count": len(bank["prior"]),
        "purpose": "synthetic screening only",
    }
    materialize(initial, task, out, destination="first", stress=stress)
    require(initial.get("package"), "initial choice failed numerical checks")
    motor_test(first)
    forecast = None
    entry = run_camera(first, physical_model, first)
    stages = [entry]
    reading = None
    if entry["projection"]["passed"]:
        history = [{"action": "retain"}]
    elif entry["tracker"]["flags"] or None in entry["cue"].values():
        history = [{"action": "measure", "request": "No usable synthetic tracking. Inspect the clip."}]
    else:
        history, reading = choose(
            allowed,
            bank["prior"],
            name,
            entry["cue"],
            lambda k: physical_model.grip if k == "grip" else physical_model.power,
            agreement=agreement,
            measure=measure,
        )
        decision = history[-1]
        if decision["decision"].get("support", 0):
            from .forecast import propose

            detail = decision["decision"]
            tag = [detail["request"], detail["reading"]] if detail.get("reading") else None
            observation = {
                "result": "fail",
                "trial_id": "lab-" + scene,
                "design_sha256": entry["design_sha256"],
                "course_sha256": sha(first / "course.json"),
                "clip_sha256": entry["clip_sha256"],
                "synthetic": True,
                **entry["cue"],
            }
            forecast = propose(
                bank, name, observation, allowed, guard=not agreement, reading=tag, agreement=agreement
            )
            save(out / "forecast.json", forecast)
        if "variant" in decision:
            # This precommits the second choice before the second simulated test.
            save(
                out / "proposal.json",
                {
                    "first_design": entry["design_sha256"],
                    "next": decision["variant"],
                    "source_clip": entry["clip_sha256"],
                    "synthetic": True,
                },
            )
            materialize(decision, task, out)
            if "package" in decision:
                motor_test(out / "next")
                stages.append(run_camera(out / "next", physical_model, out / "next"))
    chassis_count = len({chassis(r["variant"]) for r in stages})
    price = 0.8 * chassis_count + 0.2 * len(stages) + 0.1 * int(bool(reading))
    report = {
        "policy": "agreement" if agreement else "conditional",
        "extra_readings": measure,
        "by_program": forecast["model"]["predictions"] if forecast and agreement else None,
        "forecast_fingerprint": forecast["fingerprint"] if forecast else None,
        "forecast": forecast["model"]["assumed_parameter_means"] if forecast else None,
        "proposal_count": len(allowed),
        "scope": "Synthetic demonstration only. No field observations, measurement or device operation.",
        "scene": scene,
        "world": asdict(physical_model),
        "stages": stages,
        "decisions": history,
        "reading": reading,
        "chassis": chassis_count,
        "proxy_cost": round(price, 4),
        "physical_trials": 0,
        "physical_pass": None,
    }
    report["description"] = {
        "overrun": "Motor output is 11% above nominal and commands are 100 ms late.",
        "weak": "Motor output is 18% below nominal.",
        "load": "Grip is 0.94, power is 0.82 of nominal and commands are 20 ms late.",
        "slip": "The grip coefficient is reduced to 0.64.",
        "nominal": "The rig is set to nominal conditions.",
    }[scene]
    save(out / "lab.json", report)
    html = (ROOT / "forge/viewer/lab.html").read_text()
    blob = json.dumps(report, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    (out / "index.html").write_text(html.replace("@LAB@", blob))
    return report
