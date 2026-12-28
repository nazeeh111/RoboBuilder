"""Proof-carrying replay and operator-adjudicated feedback. Never send commands."""

from __future__ import annotations

from pathlib import Path

from .active import advise, chassis
from .design import check_input, inspect
from .evidence import REF, SITE, dataset, gallery
from .io import ROOT, STUDY, digest, read, require, save, sha
from .judge import check_binding
from .package import bundle, exact_verdict, named_spec, verify
from .physics import terrain
from .policy import diagnose, load_model
from .search import projected, verify_convergence
from .videos import ROPE, load_signals, observe, verify_live
from .vision import frames, signals


def replay(site=None):
    from .trials import rope_lineage

    rows, _ = dataset("development")
    case = next(r for r in rows if r["id"] == ROPE)
    clip = load_signals("development", rows)[ROPE]
    if site:
        live = observe(gallery(site), case)
        verify_live(live, clip)
    proof = read(STUDY / "rope-verdict.json")
    v = check_binding(proof["verdict"], REF / case["path"], "rope", 1, ROPE)
    require(v["passed"] and not case["crossed"], "the documented discrepancy is absent")
    require(v["params_sha256"] == sha(ROOT / "robobuilder/sim/params/learned.json"), "parameter drift")
    advice = diagnose(load_model(), [(case, clip)])
    bases = []
    # The current two-loop cap rejects the three-loop design. Diagnose the old
    # observation under its actual rules, then recheck alternatives under today's.
    from robobuilder.validate import validate

    for r in rows:
        if (r["bench"], r["level"]) != ("rope", 1) or r["specs"]:
            continue
        result = validate(str(REF / r["path"]), "rope", 1)
        if result["ok"] and not result["review"]["critical"]:
            bases.append({"id": r["id"], "design_sha256": r["design_sha256"], "path": r["path"]})
    return {
        "case": ROPE,
        "gallery": SITE,
        "design_sha256": case["design_sha256"],
        "media": "freshly decoded and checked" if site else "committed numerical observations",
        "source_sha256": {"simulation": case["sim_sha256"], "field": case["real_sha256"]},
        "historical_simulation": {
            "passed": True,
            "time_s": v["plain"]["time_s"],
            "run": proof["run"],
            "rules": case["rules"],
        },
        "physical": {"crossed": False, "observation": "remained at the departure edge"},
        "contrast": {k: clip[k] for k in ("sim", "real", "active_fraction_delta", "span_delta", "scope")},
        "diagnosis": advice,
        "current_eligibility": {"chain_loops": case["chains"], "limit": 2, "eligible": case["chains"] <= 2},
        "alternatives_passing_current_static_checks": bases,
        "independent_historical_retest": clip["historical_redesign"],
        "published_trials": rope_lineage(),
        "transfer": "The filmed redesign has its own retest. It supplies no label for any proposed edit.",
    }


def _identity(package, video):
    from .trials import source

    m = verify(package)
    archive = read(STUDY / "media.json")
    require(archive["source"] == SITE, "unrecognized archive")
    h = sha(video)
    known = {r["sha256"] for r in archive["media"]}
    known.update(r["clip"] for r in source()["trials"] if r["clip"])
    require(
        h not in known,
        "a previously published clip cannot be used as a new trial",
    )
    from .lab import MARK

    with Path(video).open("rb") as f:
        # The lab fixture carries an explicit origin statement in the MP4 header
        # or trailer. Hash checks below cover the published datasets separately.
        start = f.read(65536)
        f.seek(max(0, Path(video).stat().st_size - 65536))
        require(MARK.encode() not in start + f.read(), "synthetic lab video is not a field observation")
    return {
        "trial_id": "",
        "new_capture": False,
        "grip": None,
        "design_sha256": m["design_sha256"],
        "course_sha256": sha(Path(package) / "course.json"),
        "clip_sha256": h,
        "result": "unknown",
        "camera": None,
        "approach_frame": None,
        "motor_scale": None,
        "fixed_camera": False,
        "operator_reviewed": False,
    }


def trial_contract(package, video):
    record = _identity(package, video)
    frames(video)  # A placeholder file cannot be registered as a new physical observation.
    return record


def _check_trial(package, video, event):
    expected = _identity(package, video)
    require(set(event) == set(expected), "unexpected trial fields")
    for k in ("design_sha256", "course_sha256", "clip_sha256"):
        require(event[k] == expected[k], f"{k} mismatch")
    for subset in ("development", "reserved"):
        for row in read(STUDY / f"{subset}.json")["cases"]:
            require(
                event["clip_sha256"] not in (row.get("real_sha256"), row.get("sim_sha256")),
                "gallery footage cannot label a new build",
            )
    demo = read(STUDY / "motion-development.json")["observations"][ROPE]["historical_redesign"]
    require(event["clip_sha256"] not in demo["sha256"].values(), "historical retest cannot label a new build")
    require(isinstance(event["trial_id"], str) and event["trial_id"].strip(), "missing trial identity")
    require(event["trial_id"] == event["trial_id"].strip(), "whitespace in trial identity")
    require(event["result"] in ("unknown", "pass", "fail"), "unknown outcome")
    require(event["camera"] in (None, "tip", "blocked", "long", "short"), "unknown camera cue")
    t = event["approach_frame"]
    require(t is None or (type(t) is int and 0 <= t <= 80), "invalid approach frame")
    for name in ("motor_scale", "grip"):
        value = event[name]
        require(value is None or (type(value) in (float, int) and 0 < value < 3), f"invalid {name}")
    require(
        type(event["new_capture"]) is bool
        and type(event["fixed_camera"]) is bool
        and type(event["operator_reviewed"]) is bool,
        "camera and review flags must be boolean",
    )
    if event["result"] != "unknown":
        require(event["new_capture"] is True, "a new physical capture must be attested")
        require(event["operator_reviewed"] is True, "an observed outcome requires human adjudication")
    return signals(frames(video))


def next_action(controls, bank, name, observation, scale=None):
    """A measured motor ratio is a separately purchased assay, never guessed from the clip."""
    require(name in controls, "package not in calibrated library")
    require(set(controls) and all(set(w) >= set(controls) for w in bank.values()), "missing physics columns")
    require(observation["camera"] in ("tip", "blocked", "long", "short"), "unsupported failure cue")
    require(
        type(observation["approach_frame"]) is int and 0 <= observation["approach_frame"] <= 80,
        "use 8 Hz from GO to the 200 mm marker, capped at 80",
    )
    if len(controls) < 2:
        return {
            "action": "stop",
            "reason": "no other verified design fits this stock",
            "decision": {"support": 0},
        }
    decision = advise(sorted(controls), bank, name, observation)
    candidate = decision["default"]
    if decision["observe"]:
        if scale is None:
            return {
                "action": "measure",
                "request": "Measure the no-load motor speed divided by its nominal value. "
                "Supply the ratio in motor_scale. Keep the same design and trial hashes.",
                "decision": decision,
            }
        require(type(scale) in (int, float) and 0.1 <= scale <= 2, "implausible speed ratio")
        label = "weak" if scale < 0.91 else "strong" if scale > 1.035 else "normal"
        candidate = decision["after"][label]
        decision.update(measurement=label, changed=candidate != decision["default"])
    if candidate is None:
        return {
            "action": "stop",
            "reason": "no remaining option has positive expected utility",
            "decision": decision,
        }
    return {
        "action": "correct_and_reprogram" if chassis(candidate) == chassis(name) else "revise",
        "variant": candidate,
        "decision": decision,
        "physical_pass": None,
    }


def guarded_action(controls, bank, first, event, *, agreement=False, measure=True):
    from .rescue import bin_reading, decide

    if agreement:
        from .agreement import Policy

        advice = Policy().decide(sorted(controls), first, event, measure=measure)
    else:
        advice = decide(sorted(controls), first, event, bank, measure=measure)
    candidates = advice["choices"]
    scores = advice.get("success", {})
    if advice["action"] == "unknown":
        return {
            "action": "measure",
            "request": "Out of scope. Collect a matched trajectory before redesign.",
            "decision": advice,
        }
    if advice["action"] == "measure":
        key = advice["request"]
        field = "grip" if key == "grip" else "motor_scale"
        if event[field] is None:
            instruction = (
                "Measure effective drive grip on a sample of the same board. Supply the dimensionless grip ratio."
                if field == "grip"
                else "Measure no-load motor speed divided by nominal speed. Supply motor_scale."
            )
            return {"action": "measure", "request": instruction, "decision": advice}
        reading = bin_reading(key, event[field])
        alternative = advice["after"][reading]
        scores = alternative["success"]
        candidates = alternative["choices"]
        advice["reading"] = reading
    if not candidates:
        return {
            "action": "stop",
            "reason": "no positive-value alternative under the assumptions",
            "decision": advice,
        }
    k = max(candidates, key=lambda item: 5 * scores[item] - 0.8 * (chassis(item) != chassis(first)))
    return {
        "action": "correct_and_reprogram" if chassis(k) == chassis(first) else "revise",
        "variant": k,
        "decision": advice,
        "physical_pass": None,
    }


def workspace(meta, task, folder):
    """Build the allowed proposals under exactly the package stock and fabrication limits."""
    require(
        (task["bench"], task["level"]) == ("ramp", 1) and meta["task"] == "ramp_L1",
        "the active bank is only valid on ramp level one",
    )
    require(meta["stock_sha256"] == digest(task["inventory"]), "inventory changed since packaging")
    current = meta["variant"]
    allowed, bank = feasible(task, folder, current)
    require(
        current in allowed and allowed[current]["sha256"] == meta["design_sha256"],
        "out-of-bank build or incompatible constraints",
    )
    return current, {k: v["sha256"] for k, v in allowed.items()}, bank


def feasible(task, folder, current=None):
    """Filter the exact programs for which we have both contact and official checks."""
    require((task["bench"], task["level"]) == ("ramp", 1), "the bank is limited to ramp level one")
    bank = read(STUDY / "decision-bank.json")
    require(bank["source_sha256"] == sha(ROOT / "native/terrain.cpp"), "stale projection bank")
    excluded = set(task["exclude"])
    allowed = {}
    for key, h in bank["controls"].items():
        if key != current and excluded.intersection((key, chassis(key), h)):
            continue
        _, p = named_spec(key, folder / "work" / key)
        require(sha(p) == h, "action catalogue drift")
        check = inspect(p, task)
        if check["ok"]:
            verdict = exact_verdict(p, task)
            require(
                verdict["passed"] and verdict["verification"]["origin"] == "recorded",
                "library program lacks a matching official check",
            )
            allowed[key] = {
                "sha256": h,
                "mass_g": check["stats"]["mass_g"],
                "nominal_s": verdict["plain"]["time_s"],
                "stress_passes": sum(row[key]["passed"] for row in bank["prior"].values()),
            }
    return allowed, bank


def materialize(result, task, folder, *, destination="next", stress=None):
    """Withhold a numerically unstable follow-up, and require a clean official verdict."""
    if "variant" in result:
        key = result["variant"]
        build, p = named_spec(key, folder / "work" / key)
        verdict = exact_verdict(p, task)
        m = projected(p, build)
        d = read(p)
        step = verify_convergence(
            {
                "model": m,
                "course": terrain("ramp", 1, m, d.get("start_gap_mm")),
                "program": d["motor_program"],
            }
        )
        if step["stable"]:
            result["package"] = bundle(
                p,
                task,
                build,
                folder / destination,
                key=key,
                verdict=verdict,
                convergence=step,
                stress=stress,
            )
        else:
            result.update(action="measure", request="The numerical step test disagrees. Withhold this build.")


def feedback(
    package, video, event, task, folder, *, calibration=None, guard=False, agreement=False, measure=True
):
    """Process a new, explicitly adjudicated trial without touching the historical experiment."""
    package, folder = Path(package), Path(folder)
    require(guard or agreement or measure, "disable extra readings with the conditional or agreement policy")
    require(not (guard and agreement), "select one feedback method")
    signal = _check_trial(package, video, event)
    meta = read(package / "manifest.json")
    require(not folder.exists() or not any(folder.iterdir()), "feedback output must be empty")
    task = check_input(task)
    require(
        meta["task"] == "ramp_L1" and (task["bench"], task["level"]) == ("ramp", 1),
        "the active bank is only valid on ramp level one",
    )
    require(meta["stock_sha256"] == digest(task["inventory"]), "inventory changed since packaging")
    result = {
        "trial": dict(event),
        "signals": signal,
        "program_sha256": meta["files"]["program.json"],
        "policy": "agreement" if agreement else "guard" if guard else "active",
        "extra_readings": measure,
    }
    if calibration is not None:
        from .tracker import red_track, timing

        trace = timing(red_track(video), calibration)
        result["track"] = trace
        if event["approach_frame"] is not None and trace["approach_frame"] is not None:
            require(
                abs(event["approach_frame"] - trace["approach_frame"]) <= 1,
                "manual and marker timing disagree",
            )
        event = {**event, "approach_frame": trace["approach_frame"]}
        signal["flags"].extend(trace["flags"])
    if event["result"] == "pass":
        result.update(action="retain", reason="logged for this design and trial only")
    elif (
        event["result"] == "unknown"
        or not event["fixed_camera"]
        or signal["flags"]
        or event["camera"] is None
        or event["approach_frame"] is None
    ):
        result.update(
            action="measure",
            request="Use a stationary calibrated side view. Mark GO, the 200 mm line, "
            "the crest and the safe end of the board. Adjudicate and record the failure cue.",
        )
    else:
        current, allowed, bank = workspace(meta, task, folder)
        advice = (
            guarded_action(allowed, bank["prior"], current, event, agreement=agreement, measure=measure)
            if guard or agreement
            else next_action(allowed, bank["prior"], current, event, event["motor_scale"])
        )
        result.update(advice)
        from .forecast import propose

        detail = advice["decision"]
        actual = None
        if detail.get("reading"):
            actual = [detail.get("request", "speed"), detail["reading"]]
        elif detail.get("observe") and event.get("motor_scale") is not None:
            from .rescue import bin_reading

            actual = ["speed", bin_reading("speed", event["motor_scale"])]
        if detail.get("support", 1) > 0:
            candidate = propose(
                bank, current, event, allowed, guard=guard, reading=actual, agreement=agreement
            )
            save(folder / "forecast.json", candidate)
            result["forecast_fingerprint"] = candidate["fingerprint"]
        result["decision_basis"] = (
            "Synthetic prior, conditional on operator-supplied observations. Prospective only."
        )
        materialize(result, task, folder)
    save(folder / "decision.json", result)
    return result
