"""Proof-carrying replay and operator-adjudicated feedback. Never send commands."""
from __future__ import annotations

from pathlib import Path

from .active import BINS, advise, catalogue, chassis
from .design import Build, check_input, inspect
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
    rows, _ = dataset("development")
    case = next(r for r in rows if r["id"] == ROPE)
    clip = load_signals("development", rows)[ROPE]
    if site:
        live = observe(gallery(site),case)
        verify_live(live,clip)
    proof = read(STUDY/"rope-verdict.json")
    v = check_binding(proof["verdict"],REF/case["path"],"rope",1,ROPE)
    require(v["passed"] and not case["crossed"], "the documented discrepancy is absent")
    require(v["params_sha256"] == sha(ROOT/"robobuilder/sim/params/learned.json"), "parameter drift")
    advice = diagnose(load_model(),[(case,clip)])
    bases = []
    # The current two-loop cap rejects the three-loop design. Diagnose the old
    # observation under its actual rules, then recheck alternatives under today's.
    from robobuilder.validate import validate
    for r in rows:
        if (r["bench"],r["level"]) != ("rope",1) or r["specs"]:
            continue
        result = validate(str(REF/r["path"]),"rope",1)
        if result["ok"] and not result["review"]["critical"]:
            bases.append({"id":r["id"], "design_sha256":r["design_sha256"],"path":r["path"]})
    return {"case":ROPE, "gallery":SITE,"design_sha256":case["design_sha256"],
            "media":"freshly decoded and checked" if site else "committed numerical observations",
            "source_sha256":{"simulation":case["sim_sha256"],"field":case["real_sha256"]},
            "historical_simulation":{"passed":True, "time_s":v["plain"]["time_s"],
                                     "run":proof["run"],"rules":case["rules"]},
            "physical":{"crossed":False,"observation":"remained at the departure edge"},
            "contrast": {k:clip[k] for k in ("sim","real","active_fraction_delta","span_delta","scope")},
            "diagnosis":advice,
            "current_eligibility":{"chain_loops":case["chains"],"limit":2,"eligible":case["chains"]<=2},
            "alternatives_passing_current_static_checks":bases,
            "independent_historical_retest":clip["historical_redesign"],
            "transfer":"The filmed redesign has its own retest. It supplies no label for any proposed edit."}


def trial_contract(package, video):
    m = verify(package)
    return {"trial_id":"", "design_sha256":m["design_sha256"],
            "course_sha256":sha(Path(package)/"course.json"), "clip_sha256":sha(video),
            "result":"unknown", "camera":None, "approach_frame":None, "motor_scale":None,
            "fixed_camera":False, "operator_reviewed":False}


def _check_trial(package, video, event):
    expected = trial_contract(package,video)
    require(set(event) == set(expected), "unexpected trial fields")
    for k in ("design_sha256","course_sha256","clip_sha256"):
        require(event[k] == expected[k], f"{k} mismatch")
    for subset in ("development","reserved"):
        for row in read(STUDY/f"{subset}.json")["cases"]:
            require(event["clip_sha256"] not in (row.get("real_sha256"),row.get("sim_sha256")),
                    "gallery footage cannot label a new build")
    demo = read(STUDY/"motion-development.json")["observations"][ROPE]["historical_redesign"]
    require(event["clip_sha256"] not in demo["sha256"].values(), "historical retest cannot label a new build")
    require(isinstance(event["trial_id"],str) and event["trial_id"].strip(), "missing trial identity")
    require(event["result"] in ("unknown","pass","fail"), "unknown outcome")
    if event["result"] != "unknown":
        require(event["operator_reviewed"] is True, "an observed outcome requires human adjudication")


def next_action(controls, bank, name, observation, scale=None):
    """A measured motor ratio is a separately purchased assay, never guessed from the clip."""
    require(name in controls, "package not in calibrated library")
    require(set(controls) and all(set(w) >= set(controls) for w in bank.values()), "missing physics columns")
    require(observation["camera"] in ("tip","blocked","long","short"), "unsupported failure cue")
    require(type(observation["approach_frame"]) is int and 0 <= observation["approach_frame"] <= 80,
            "use 8 Hz from GO to the 200 mm marker, capped at 80")
    if len(controls)<2:
        return {"action":"stop","reason":"no other verified design fits this stock"}
    decision = advise(sorted(controls),bank,name,observation)
    candidate = decision["default"]
    if decision["observe"]:
        if scale is None:
            return {"action":"measure","request":"Measure the no-load motor speed divided by its nominal value. "
                    "Supply the ratio in motor_scale. Keep the same design and trial hashes.", "decision":decision}
        require(type(scale) in (int,float) and .1 <= scale <= 2, "implausible speed ratio")
        label = "weak" if scale < .91 else "strong" if scale > 1.035 else "normal"
        candidate = decision["after"][label]
        decision.update(measurement=label, changed=candidate!=decision["default"])
    if candidate is None:
        return {"action":"stop","reason":"no remaining option has positive expected utility","decision":decision}
    return {"action":"correct_and_reprogram" if chassis(candidate)==chassis(name) else "revise",
            "variant":candidate, "decision":decision, "physical_pass":None}


def feedback(package, video, event, task, folder):
    """Process a new, explicitly adjudicated trial without touching the historical experiment."""
    package, folder = Path(package), Path(folder)
    _check_trial(package,video,event)
    meta = read(package/"manifest.json")
    require(not folder.exists() or not any(folder.iterdir()), "feedback output must be empty")
    task = check_input(task)
    require(meta["task"] == "ramp_L1" and (task["bench"],task["level"])==("ramp",1),
            "the active bank is only valid on ramp level one")
    require(meta["stock_sha256"]==digest(task["inventory"]), "inventory changed since packaging")
    signal = signals(frames(video))
    result = {"trial":event,"signals":signal,"program_sha256":meta["files"]["program.json"]}
    if event["result"]=="pass":
        result.update(action="retain", reason="logged for this design and trial only")
    elif (event["result"]=="unknown" or not event["fixed_camera"] or signal["flags"]
          or event["camera"] is None or event["approach_frame"] is None):
        result.update(action="measure",request="Use a stationary calibrated side view. Mark GO, the 200 mm line, "
                      "the crest and the safe end of the board. Adjudicate and record the failure cue.")
    else:
        bank = read(STUDY/"decision-bank.json")
        require(bank["source_sha256"] == sha(ROOT/"native/terrain.cpp"), "stale projection bank")
        ids = bank["controls"]
        current = meta["variant"]
        require(current in ids and ids[current]==meta["design_sha256"],"out-of-bank build or program")
        allowed = {}
        for key in ids:
            _, p = named_spec(key,folder/"work"/key)
            require(sha(p)==ids[key], "action catalogue drift")
            if inspect(p,task)["ok"]:
                allowed[key]=ids[key]
        advice = next_action(allowed,bank["prior"],current,event,event["motor_scale"])
        result.update(advice)
        if "variant" in result:
            key = result["variant"]
            build,p = named_spec(key,folder/"work"/key)
            verdict = exact_verdict(p,task)
            m = projected(p,build)
            d = read(p)
            step = verify_convergence({"model":m, "course":terrain("ramp",1,m,d.get("start_gap_mm")),
                                       "program":d["motor_program"]})
            if step["stable"]:
                result["package"] = bundle(p,task,build,folder/"next",key=key,verdict=verdict,convergence=step)
            else:
                result.update(action="measure", request="The numerical step test disagrees. Withhold this build.")
    save(folder/"decision.json",result)
    return result
