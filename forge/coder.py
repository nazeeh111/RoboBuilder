"""Offline shared coding model with an executable, finite, auditable robot language."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from random import Random
import hashlib
import json
import os
import re
import subprocess
import time
import tempfile

from .active import (BINS, VARIANTS, Experiment, catalogue, chassis, generate_bank, summarize, advise,
                     SCORE)
from .evaluate import ARMS, compare_policies, grouped, intervals, resample
from .evidence import SPLIT
from .io import ROOT, STUDY, digest, read, require, save, sha
from .judge import check_binding
from .package import named_spec
from .physics import Conditions

MODEL = "7f4030143c1c477224c5434f8272c662a8b042079a0a584f0a27a1684fe2e1fa"
VERSION = "13741"
ARGS = ["-c","768","-t","2","--device","none","--no-op-offload","--no-kv-offload","--fit","off",
        "-ngl","0","--no-warmup","--no-display-prompt","--no-conversation","--offline","--temp","0.7",
        "-n","96"]
PREAMBLE = ("Write one robot program. Drive a 4WD brick robot up a 30-degree 460 mm ramp. "
            "Reach a 352 mm plateau and stop on it without falling. Use two L motors, four 62 mm "
            "tyres, 29 pieces. Select rail length in studs, gear teeth, starting gap in mm "
            "and absolute motor events in ms. Motor levels 1 to 7 drive, B brakes. "
            "Both motors run together. Output only legal source code.")


def code(key, design):
    _, width, teeth, _ = key.split("-")
    gap = design.get("start_gap_mm","DEFAULT")
    events = " ".join(f"{round(1000*c['t'])}={'B' if c['level']=='brake' else c['level']}"
                      for c in design["motor_program"])
    return f"rail({int(width)//8+2}) gear({teeth.replace('x',',')}) gap({gap}) motor({events})"


def library(folder):
    """A bijective codebook. Only the verifier reads official pass/fail labels."""
    original = read(STUDY/"baseline.json")["verdicts"]["pair"]
    checks = {"pair-96-8x24-p0":original, **read(STUDY/"shortlist.json")["verdicts"],
              **read(STUDY/"diversity-verdicts.json")["verdicts"]}
    programs, cases = {}, {}
    for key,v in sorted(checks.items()):
        build, path = named_spec(key,Path(folder)/key)
        check_binding(v,path,"ramp",1)
        program = code(key, read(path))
        require(program not in programs, "ambiguous robot source")
        programs[program] = key
        cases[key] = {"sha256":sha(path), "passed":v["passed"], "s":v["plain"]["time_s"],
                      "failure":v["plain"]["failure"]}
    require(len(programs)==16, "language drift")
    return programs, cases


def conditions():
    rng = Random(696173)
    worlds, readings = {}, {}
    for cell in range(10):
        mu,power,delay,lip,short = [rng.uniform(a,b) for a,b in
                                   ((.62,1.02),(.80,1.11),(0,.110),(0,.004),(0,.038))]
        for seed in SPLIT["seeds"]:
            name = f"{cell}/{seed}"
            local = Random("coder-v1/"+name)
            c = Conditions(grip=mu+local.uniform(-.02,.02),power=power+local.uniform(-.02,.02),
                           delay=delay,drag=local.uniform(.018,.061),shift=local.uniform(-.006,.006))
            worlds[name] = (c,lip,-short)
            label = "weak" if c.power < .91 else "strong" if c.power>1.035 else "normal"
            readings[name] = label if local.random()>=.1 else local.choice([b for b in BINS if b!=label])
    return worlds, readings


def prompt(events):
    details = "\n".join(events) if events else "Start with your best design."
    return (f"<|im_start|>system\n{PREAMBLE}<|im_end|>\n<|im_start|>user\n{details}\n"
            "Generate another valid, unused program. /no_think<|im_end|>\n"
            "<|im_start|>assistant\n<think>\n\n</think>\n\n")


def grammar(programs):
    return "root ::= " + " | ".join(json.dumps(k) for k in sorted(programs)) + "\n"


class Generator:
    """A frozen completion can be replayed without a model. No generated text is evaluated as Python."""
    def __init__(self, cache, *, live=False):
        self.cache=cache
        self.live=live
        if live:
            self.exe=os.environ["LLAMA_COMPLETION"]
            self.model=os.environ["RB_GGUF"]
            with open(self.model,"rb") as f:
                require(hashlib.file_digest(f,"sha256").hexdigest()==MODEL,"wrong GGUF")
            v=subprocess.run([self.exe,"--version"],text=True,capture_output=True,check=True)
            require(f"build {VERSION}" in v.stdout+v.stderr,"wrong runtime")

    def emit(self, history, remaining, seed):
        msg = prompt(history)
        syntax = grammar(remaining)
        key=digest([msg,syntax,seed,MODEL,VERSION,ARGS])
        if key not in self.cache:
            require(self.live, f"missing cached completion {key}")
            with tempfile.TemporaryDirectory(prefix="rb-model-") as tmp:
                file=Path(tmp)/"input"
                file.write_text(msg)
                rules=Path(tmp)/"code.gbnf"
                rules.write_text(syntax)
                start=time.monotonic()
                result=subprocess.run([self.exe,"-m",self.model,*ARGS,"--seed",str(seed),
                       "--grammar-file",str(rules),"-f",str(file)],stdin=subprocess.DEVNULL,
                       capture_output=True,text=True,timeout=1200)
                elapsed=time.monotonic()-start
                require(result.returncode==0,"completion failed: "+result.stderr[-220:])
                answer=result.stdout.strip().removesuffix("[end of text]").strip()
                def tokens(label):
                    match=re.search(r"I common_perf_print:\s+"+label+r"\s*=\s*[\d.]+\s+ms\s*/\s*(\d+)",result.stderr)
                    require(match is not None,"missing model accounting")
                    return int(match[1])
                self.cache[key]={"source":answer,"seed":seed,"prompt_tokens":tokens("prompt eval time"),
                                 "eval_runs":tokens("eval time"),"wall_s":round(elapsed,3)}
            self.checkpoint(key)
        entry = self.cache[key]
        require(entry["seed"]==seed and entry["prompt_tokens"] <= 672 and entry["eval_runs"]<=96,
                "coding model budget violation")
        return key,entry["source"]

    def checkpoint(self,key):
        pass


def run_episode(arm, seed, common, cases, model, lab, prior):
    remaining = dict(common)
    by_key = {v:k for k,v in common.items()}
    approved = sorted(k for k in cases if cases[k]["passed"])
    calls,checks,actions,events = [],[],[],[]
    hint=None
    for attempt in range(4):
        call,src=model.emit(events,remaining,seed+101*attempt)
        calls.append(call)
        if src not in remaining:
            actions.append("malformed")
            break
        key=remaining.pop(src)
        v=cases[key]
        checks.append(key)
        if not v["passed"]:
            events.append(f"{src} simulation failed: {v['failure']}.")
            continue
        seen=lab.run(key)
        if seen["passed"] or len(lab.tried)==2:
            break
        events.append(f"{src} passed simulation. Try a different program.")
        if arm!="upstream":
            sampled=seen["track_px"][::4][:10]
            events.append(f"Alternate-world video: {seen['camera']}. Horizontal pixels every 0.5 s: {sampled}. "
                          "Long means overrun. Short means it stopped early.")
        if arm=="learned":
            d=advise(approved,prior,key,seen)
            hint=d["default"]
            if d["observe"]:
                reading=lab.measure()
                actions.append("measure")
                hint=d["after"][reading]
                events.append(f"Measured motor speed bin: {reading}.")
            if hint is None:
                actions.append("stop")
                break
            actions.append("correct" if chassis(key)==chassis(hint) else "revise")
            events.append(f"Updated simulator recommends {by_key[hint]}.")
    success=bool(lab.winner)
    usage=[model.cache[k] for k in calls]
    require(lab.cost<=2.30 and len(checks)<=4, "episode limit")
    return {"arm":arm,"seed":seed,"level":1,"menu":sorted(common.values()),
            "tries":lab.tried,"success":success,"chassis":len(lab.chassis),
            "wasted_chassis":len(lab.chassis)-int(success),"actions":actions,
            "cost":lab.cost,"requests":int(lab.requested),"waste":len(lab.tried)-int(success),
            "utility":SCORE*success-lab.cost,"experiments":len(lab.tried),"advice":{},
            "model_calls":calls,"official_checks":checks,"hint":hint,
            "prompt_tokens":sum(v["prompt_tokens"] for v in usage),
            "eval_runs":sum(v["eval_runs"] for v in usage),
            "logical_inference_s":round(sum(v["wall_s"] for v in usage),3)}


def study(model, folder, oracle):
    codes,cases=library(folder/"programs")
    prior=read(STUDY/"decision-bank.json")["prior"]
    _,readings=conditions()
    require(set(oracle)==set(readings),"missing configuration")
    trials=[]
    for name in sorted(oracle):
        cell,seed=name.split("/")
        for arm in ARMS:
            lab=Experiment(oracle[name],readings[name])
            e=run_episode(arm,int(seed),codes,cases,model,lab,prior)
            trials.append({"bench":cell,**e})
        require(len({e["model_calls"][0] for e in trials[-3:]})==1,"unpaired starting call")
        if model.live:
            print("finished",name,len(model.cache),"unique calls",flush=True)
    comparison=compare_policies(trials)
    for arm in ARMS:
        rows=[t for t in trials if t["arm"]==arm]
        summary=summarize(rows)
        summary.pop("changed_by_assay")
        summary.update(inferences=sum(len(r["model_calls"]) for r in rows),
                       judge_checks=sum(len(r["official_checks"]) for r in rows),
                       logical_inference_s=round(sum(r["logical_inference_s"] for r in rows),3),
                       invalid_outputs=sum("malformed" in r["actions"] for r in rows),
                       prompt_tokens=sum(r["prompt_tokens"] for r in rows),
                       evaluation_runs=sum(r["eval_runs"] for r in rows))
        comparison["summary"][arm]=summary
    comparison.update(episodes=trials,model_sha256=MODEL,llama_build=VERSION,unique_calls=len(model.cache),
                      codebook=codes,oracle_digest=digest(oracle))
    return comparison


def run(folder,live):
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    cache_file=folder/"completions.json"
    cache=read(cache_file) if cache_file.exists() else {}
    gen=Generator(cache,live=live)
    def checkpoint(_key):
        tmp=save(folder/"incomplete.json",cache)
        tmp.replace(cache_file)
    gen.checkpoint=checkpoint
    source=folder/"oracle.json"
    if not source.exists():
        require(live,"no oracle supplied")
        controls,_=catalogue(folder/"controls")
        worlds,_=conditions()
        observed={}
        for i in range(10):
            group={k:v for k,v in worlds.items() if k.startswith(str(i)+"/")}
            observed.update(generate_bank(controls,group))
            print("bank",i,flush=True)
        save(source,observed)
    report=study(gen,folder,read(source))
    save(folder/"report.json",report)
    print(report["summary"],flush=True)


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("--live",action="store_true",help="run local inference and C++ simulations")
    p.add_argument("--out",type=Path,default=Path("out/coder"))
    opt=p.parse_args()
    run(opt.out,opt.live)
