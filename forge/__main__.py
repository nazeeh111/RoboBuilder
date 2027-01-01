"""Run from the repository root with python -m forge."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

from .io import ROOT, read, require, save
from .package import PLANS, archive, design_task, motor_test, named, verify


def parser():
    cmd = argparse.ArgumentParser(
        prog="python -m forge",
        description="Design a robot, check the original simulator and compare predictions with filmed trials.",
        epilog="Start with 'build --out out/Ridge96' or 'replay'. These commands do not operate hardware.",
    )
    sub = cmd.add_subparsers(required=True, dest="command")
    p = sub.add_parser("commission", help="select a dry ramp kit and timing policy from parts and drawing options")
    p.add_argument("task", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--design", type=Path, help="exact installed P88 or P96 with the 3.05 s brake")
    p.add_argument("--inventory", type=Path)
    p.add_argument("--zip", type=Path)
    p.add_argument("--rise-mm", type=float)
    p.add_argument("--crest-mm", type=float)
    p.add_argument("--simulate", action="store_true", help="run new Linux MuJoCo checks on these drawings")
    p = sub.add_parser("check-commission", help="reproduce a ramp selection and all emitted files")
    p.add_argument("folder", type=Path)
    p = sub.add_parser("preload", help="build a dry camera kit with an installed stop and earlier options")
    p.add_argument("--frame", choices=("P88", "P96", "V88", "V96"), required=True)
    p.add_argument("--inventory", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--zip", type=Path)
    p = sub.add_parser("check-preload", help="rebuild a preloaded kit and check every program and its player")
    p.add_argument("folder", type=Path)
    p = sub.add_parser("passage", help="check an unmarked wheel video and export a dry change or stop")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--example", choices=("pace", "ask", "joint"), help="simulated camera example")
    source.add_argument("--design", type=Path, help="exact B88, D112 or SF104 3.05 s starting file")
    for k in ("video", "camera", "retry-video", "retry-camera", "inventory", "zip"):
        p.add_argument("--" + k, type=Path)
    p.add_argument(
        "--intact",
        action="store_true",
        help="operator checked motor joints and wheel paths",
    )
    p.add_argument("--rise-mm", type=float, help="measured vertical rise, accurate to 3 mm")
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("check-passage", help="replay a dry wheel decision and verify all files")
    p.add_argument("folder", type=Path)
    p.add_argument("--video", type=Path)
    p.add_argument("--retry-video", type=Path)
    p = sub.add_parser("brake", help="export the dry 8 Hz axle-marker controller and all approved branches")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--inventory", type=Path)
    p.add_argument("--zip", type=Path)
    p.add_argument("--video", type=Path)
    p.add_argument("--setup", type=Path, help="use examples/axle-camera.json as a template")
    p = sub.add_parser("check-brake", help="verify the dry event brake and replay all examples")
    p.add_argument("folder", type=Path)
    p = sub.add_parser("retry", help="analyze a G104, E104 or T112 hub recording and save the dry decision")
    for k in ("design", "video", "setup", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    p.add_argument("--inventory", type=Path)
    p.add_argument("--retry-video", type=Path)
    p.add_argument("--retry-camera", type=Path)
    p = sub.add_parser("check-retry", help="verify a timing decision with optional re-decoding")
    p.add_argument("folder", type=Path)
    p.add_argument("--video", type=Path)
    p.add_argument("--retry-video", type=Path)
    p = sub.add_parser("repair", help="turn the first failed camera view into a dry change or a stop")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--case", help="first simulation, e.g. deck02/283")
    source.add_argument("--video", type=Path, help="uncut local side-camera MP4")
    p.add_argument("--setup", type=Path, help="first program, calibrated camera, drawing and failure report")
    p.add_argument("--inventory", type=Path, help="stock counts including installed parts")
    p.add_argument(
        "--design",
        type=Path,
        help="match the original design.json or package instead of entering a program ID",
    )
    p.add_argument(
        "--mode",
        choices=("auto", "motion", "retime"),
        default="auto",
        help="prefer a qualified time edit, use a fixed menu, or require a time edit",
    )
    p.add_argument("--out", type=Path, required=True, help="new destination")
    p = sub.add_parser("check-repair", help="replay a decision, frame evidence, patch and dry verification")
    p.add_argument("folder", type=Path)
    p.add_argument("--video", type=Path, help="re-decode the original local clip")
    p = sub.add_parser("apply-repair", help="apply a verified patch to the exact source design")
    p.add_argument("folder", type=Path)
    p.add_argument("before", type=Path)
    p.add_argument("--out", type=Path, required=True)
    tasks = {
        "build": "rebuild a named package from its design and course",
        "design": "compile a task and inventory into a simulation-verified package",
        "screen": "search hardware and commands using the C++ stress model",
    }
    for label, purpose in tasks.items():
        p = sub.add_parser(label, help=purpose, description=purpose)
        p.add_argument("--out", type=Path, required=True, help="new or empty destination")
        if label == "build":
            p.add_argument("--variant", choices=sorted(PLANS), default="ridge96")
            p.add_argument("--inventory", type=Path)
        else:
            p.add_argument("task", type=Path)
        if label != "screen":
            p.add_argument("--rerun", action="store_true", help="rerun the official judge on Linux")
            p.add_argument("--zip", type=Path, help="new ZIP file outside the output folder")
    p = sub.add_parser(
        "workbench", help="package the four offline guides, virtual demos and numerical viewer"
    )
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--zip", type=Path, help="optional new ZIP outside the destination")
    from .lab import CASES

    p = sub.add_parser("lab", help="test a full synthetic camera, measurement and redesign loop")
    p.add_argument(
        "--variant", choices=("auto", "original", "ridge96", "ridge96-prior", "ridge112"), default="auto"
    )
    p.add_argument("--agreement", action="store_true", help="use the fitted two-model policy")
    p.add_argument("--no-reading", action="store_true", help="do not buy an extra sensor reading")
    p.add_argument("--scene", choices=sorted(CASES), default="overrun")
    p.add_argument("--task", type=Path, help="original ramp level one task with stock limits")
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("catalog", help="review the published designs against a new parts bin")
    p.add_argument("task", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--with-print", action="store_true", help="allow the inspected eight-spoke wheel")
    p.add_argument("--screen-only", action="store_true", help="stop at current-rule static review")
    p.add_argument("--rerun", action="store_true")
    p = sub.add_parser("verify", help="verify a package and dry-run the IR commands")
    p.add_argument("package", type=Path)
    p = sub.add_parser("investigate", help="inspect the rope mismatch, motor swaps and independent model test")
    p.add_argument("--gallery", type=Path, help="optional local copy of the pinned gallery")
    p.add_argument("--zip", type=Path, help="save an offline reader without the source video")
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("replay", help="review a simulated rope crossing and its physical failure")
    p.add_argument("--gallery", type=Path, help="check out or use the pinned gallery and re-decode the clips")
    p.add_argument("--out", type=Path, default=Path("out/discrepancy.json"))
    p = sub.add_parser("report", help="create the offline evidence viewer and comparison ledger")
    p.add_argument("--out", type=Path, default=Path("out/evidence.html"))
    p.add_argument("--gallery", type=Path, help="optional pinned gallery checkout for local clip playback")
    p = sub.add_parser(
        "attempts", help="replay individual recorded trials and check overlap with early builds"
    )
    p.add_argument("--out", type=Path, default=Path("out/attempts.json"))
    p = sub.add_parser("compare", help="reproduce the original reserved gallery comparison")
    p.add_argument("--out", type=Path, default=Path("out/comparison.json"))
    p = sub.add_parser("score-forecast", help="test a frozen correction on a different physical build")
    p.add_argument("forecast", type=Path)
    p.add_argument("package", type=Path)
    p.add_argument("video", type=Path)
    p.add_argument("record", type=Path)
    p.add_argument("--fingerprint", required=True)
    p.add_argument("--out", required=True, type=Path)
    for name, note in (
        ("trial", "bind a new recording to a verified package"),
        ("feedback", "read a trial, update predictions and choose a next step"),
    ):
        p = sub.add_parser(name, help=note)
        p.add_argument("package", type=Path)
        p.add_argument("video", type=Path)
        p.add_argument("--out", type=Path, required=True)
        if name == "feedback":
            p.add_argument("record", type=Path)
            p.add_argument("--calibration", type=Path, help="GO and marker line for red fiducial tracking")
            methods = p.add_mutually_exclusive_group()
            methods.add_argument("--agreement", action="store_true", help="use the fitted two-model policy")
            p.add_argument(
                "--no-reading", action="store_true", help="disable extra readings with --guard or --agreement"
            )
            methods.add_argument(
                "--guard", action="store_true", help="use conditional retry and measurement pricing"
            )
            p.add_argument("--task", type=Path, default=ROOT / "examples/task.json")
    return cmd


def handle(a):
    if a.command == "investigate":
        from checks.motion.cause_report import investigation

        investigation(a.out, a.gallery, a.zip)
        return
    if a.command in ("commission", "check-commission"):
        from .repair.commission_pack import cli

        cli(a)
        return
    if a.command in ("preload", "check-preload"):
        from .repair.preload_pack import cli

        cli(a)
        return
    if a.command in ("passage", "check-passage"):
        from .repair.passage_pack import command

        command(a)
        return
    if a.command in ("brake", "check-brake"):
        from .repair import event

        if a.command == "brake":
            require(bool(a.video) == bool(a.setup), "pair a local axle marker MP4 with --setup")
            stock = read(a.inventory) if a.inventory else "upstream"
            if isinstance(stock, dict) and "inventory" in stock:
                stock = stock["inventory"]
            sample = event.read_clip(a.video, read(a.setup)) if a.video else None
            info = event.build(a.out, a.zip, stock, sample)
            if sample:
                print(sample["event"])
        else:
            info = event.verify(a.folder)
        print(
            len(info["branches_ms"]),
            "qualified brake schedules · dry preview only · no physical verification",
        )
        return
    if a.command in ("retry", "check-retry"):
        from .repair.timing import audit, run

        if a.command == "retry":
            stock = read(a.inventory) if a.inventory else "upstream"
            if isinstance(stock, dict) and "inventory" in stock:
                stock = stock["inventory"]
            info = run(
                a.out,
                a.design,
                read(a.setup),
                a.video,
                a.retry_video,
                read(a.retry_camera) if a.retry_camera else None,
                stock,
            )
            folder = a.out
        else:
            info = audit(a.folder, a.video, a.retry_video)
            folder = a.folder
            if not a.video:
                print("Replayed saved samples only. Supply the recordings to recheck video bytes.")
        print(info["action"].upper(), info["frame"], info["why"])
        if info["brake_ms"]:
            print("Proposed time", info["brake_ms"], "ms. Dry only. No physical validation.")
        print(folder / "CHANGE.md")
        return
    if a.command in ("repair", "check-repair", "apply-repair"):
        from .repair.handoff import audit, reproduce, run

        if a.command == "apply-repair":
            print(reproduce(a.folder, a.before, a.out))
            return
        if a.command == "repair":
            inventory = read(a.inventory) if a.inventory else "upstream"
            if isinstance(inventory, dict) and "inventory" in inventory:
                inventory = inventory["inventory"]
            setup = read(a.setup) if a.setup else None
            if a.design:
                from .repair.identify import bind

                require(a.video is not None, "--design verifies the starting file of a local recording")
                setup = bind(a.design, setup)
            decision = run(
                a.out,
                case=a.case,
                video=a.video,
                setup=setup,
                mode=a.mode,
                inventory=inventory,
            )
            folder = a.out
        else:
            decision = audit(a.folder, a.video)
            folder = a.folder
            if not a.video and read(folder / "observation.json")["capture"]["source"] != "synthetic":
                print(
                    "Local evidence replay uses the saved track. Supply --video to verify the original recording."
                )
        review = read(folder / "diagnostics.json")
        blocked = (review["reference"] or {}).get("status") == "hold"
        if blocked:
            print("STOP · five-second hold failed. Leave the robot unchanged.")
        else:
            print(decision["action"].upper(), decision.get("chosen") or "No change")
            print(decision["why"])
        if decision["chosen"]:
            exchange = read(folder / "exchange.json")
            print(
                f"Dry comparison · {exchange['reused']}/{exchange['source_parts']} pieces reused. Proposed brake {exchange['program_after'][-1]['t']:.2f} s."
            )
        if review["reference"]:
            print(review["reference"]["message"])
        if review["ruler"]["warning"]:
            print(review["ruler"]["warning"])
        print(folder / "CHANGE.md")
        return
    if a.command == "workbench":
        from .workbench import build

        print(build(a.out, a.zip))
        return
    if a.command == "lab":
        from .lab import run

        result = run(a.out, a.scene, a.variant, a.task, agreement=a.agreement, measure=not a.no_reading)
        print(result["scope"])
        for event in result["stages"]:
            print(
                event["variant"],
                "upstream pass",
                event["official_time_s"],
                "s, synthetic",
                event["projection"]["reason"],
            )
        print("Actions", [event["action"] for event in result["decisions"]])
        print("Proxy cost", result["proxy_cost"], a.out / "index.html")
        return
    if a.command == "catalog":
        from .catalog import rollout

        run = rollout(read(a.task), a.out, with_print=a.with_print, screen_only=a.screen_only, rerun=a.rerun)
        print(len(run["tested"]), "candidates reviewed", a.out / "search.json")
        if not a.screen_only:
            require(run["selection"], "no verified proposal in budget")
            print(motor_test(a.out / "package"), end="")
        return
    if a.command in ("build", "design", "screen"):
        require(not a.out.exists() or not any(a.out.iterdir()), "select an empty destination")
        if a.command == "screen":
            from .search import screen

            result = screen(read(a.task), a.out)
            print(result["state"], result["choice"], result["simulations"], "C++ trajectories")
            return
        if a.zip:
            require(
                not a.zip.exists() and not a.zip.resolve().is_relative_to(a.out.resolve()),
                "ZIP must be a new path outside the package",
            )
        a.out.parent.mkdir(parents=True, exist_ok=True)
        work = Path(str(a.out) + ".search")
        if a.command == "build":
            with tempfile.TemporaryDirectory(prefix="rb-inputs-") as scratch:
                named(a.variant, a.out, scratch, rerun=a.rerun, inventory_path=a.inventory)
        else:
            require(not work.exists(), f"existing search log {work}")
            design_task(read(a.task), a.out, work, rerun=a.rerun)
        if a.zip:
            archive(a.out, a.zip)
        a.package = a.out
    if a.command in ("verify", "build", "design"):
        m = verify(a.package)
        print(m["title"], m["variant"], m["design_sha256"])
        print(motor_test(a.package), end="")
        print(a.package / "viewer.html")
    elif a.command == "replay":
        from .loop import replay

        result = replay(a.gallery)
        save(a.out, result)
        print(result["case"], result["media"])
        print("Upstream pass", result["historical_simulation"]["time_s"], "seconds")
        print("Observed failure", result["physical"]["observation"])
        print("Next decision", result["diagnosis"]["action"])
        for name in ("original", "redesign"):
            case = result["published_trials"][name]
            attempts = case["trials"]
            print(
                "Author",
                name,
                case["design_sha256"][:12],
                sum(r["crossed"] is True for r in attempts),
                "/",
                len(attempts),
                "recorded crossings",
            )
    elif a.command == "report":
        from .report import create

        print(create(a.out, a.gallery))
    elif a.command == "attempts":
        from .trials import assess, observations, source

        result = assess(source(), observations())
        save(a.out, result)
        for label, metrics in result["reserved"].items():
            m = metrics["total"]
            print(
                label,
                "try zero",
                m["first_pass"],
                "/",
                m["first_known"],
                "any crossing",
                m["any_pass"],
                "/",
                m["builds"],
                "all recorded tries",
                m["all_pass"],
                "/",
                m["builds"],
            )
        print("Complete comparison", a.out)
    elif a.command == "compare":
        from .evaluate import evaluate

        result = evaluate()
        save(a.out, result)
        print(
            json.dumps(
                {"prediction": result["prediction"]["summary"], "menu": result["menu"]["summary"]}, indent=2
            )
        )
    elif a.command == "score-forecast":
        from .forecast import score
        from .loop import _check_trial

        require(not a.out.exists(), "will not overwrite an independent evaluation")
        trial = read(a.record)
        _check_trial(a.package, a.video, trial)
        manifest = verify(a.package)
        result = score(read(a.forecast), a.fingerprint, trial, manifest["variant"])
        save(a.out, result)
        print(result["status"], "Brier change", result["change"])
    elif a.command == "trial":
        from .loop import trial_contract

        require(not a.out.exists(), "will not overwrite an observation")
        save(a.out, trial_contract(a.package, a.video))
        print("Unscored operator record", a.out)
    elif a.command == "feedback":
        from .loop import feedback

        decision = feedback(
            a.package,
            a.video,
            read(a.record),
            read(a.task),
            a.out,
            calibration=read(a.calibration) if a.calibration else None,
            guard=a.guard,
            agreement=a.agreement,
            measure=not a.no_reading,
        )
        print(decision["action"], a.out / "decision.json")
        if "forecast_fingerprint" in decision:
            print("Record this before the next trial", decision["forecast_fingerprint"])


def main():
    a = parser().parse_args()
    try:
        handle(a)
    except (ValueError, RuntimeError, OSError, KeyError) as exc:
        print("RoboBuilder:", exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
