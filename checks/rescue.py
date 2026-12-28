"""Run or replay the precommitted post-failure decision experiment."""
from pathlib import Path
from collections import defaultdict, Counter
from random import Random
import argparse
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from forge.active import Experiment, catalogue, generate_bank, summarize, chassis, SCORE
from forge.coder import Generator, library, run_episode
from forge.evaluate import ARMS, grouped, intervals, resample
from forge.evidence import SPLIT
from forge.io import ROOT, STUDY, digest, read, save, require
from forge.physics import Conditions
from forge.rescue import decide, bin_reading, BINS

ALL=(*ARMS,"guard","guard_no_assay")


def cells():
    n=12
    rng=Random(510041)
    columns=[]
    for low,high in ((.60,1.04),(.76,1.14),(0,.12),(-.001,.004),(0,.045)):
        row=[low+(high-low)*(i+rng.random())/n for i in range(n)]
        rng.shuffle(row)
        columns.append(row)
    worlds,readouts={},{}
    for i,(mu,power,delay,lip,short) in enumerate(zip(*columns,strict=True)):
        for seed in SPLIT["seeds"]:
            key=f"{i}/{seed}"
            g=Random("rescue-v1/"+key)
            params=Conditions(grip=mu+g.uniform(-.015,.015), power=power+g.uniform(-.015,.015),
                              delay=delay, drag=g.uniform(.018,.061), shift=g.uniform(-.005,.005))
            worlds[key]=(params,lip,-short)
            readouts[key]={}
            for kind,actual in (("speed",params.power),("grip",params.grip)):
                label=bin_reading(kind,actual)
                readouts[key][kind]=(label if g.random()>=.10 else
                                     g.choice([v for v in BINS[kind] if v!=label]))
    return worlds,readouts


class Bench(Experiment):
    def __init__(self,bank,readings):
        super().__init__(bank,readings["speed"])
        self._sensors=readings

    def assay(self,kind):
        super().measure()
        return self._sensors[kind]


def guarded(arm, seed, common, cases, generator, lab, bank, *, policy=None):
    remaining=dict(common)
    prior=sorted(k for k,v in cases.items() if v["passed"])
    checks,history,calls,events=[],[],[],[]
    info={}
    for i in range(4):
        call,src=generator.emit(history,remaining,seed+101*i)
        calls.append(call)
        if src not in remaining:
            events.append("malformed")
            break
        key=remaining.pop(src)
        checks.append(key)
        if not cases[key]["passed"]:
            history.append(f"{src} simulation failed: {cases[key]['failure']}.")
            continue
        seen=lab.run(key)
        if seen["passed"] or len(lab.tried)==2 or i==3:
            break
        if policy is None:
            d=decide(prior,key,seen,bank,measure=arm=="guard")
        else:
            require(arm in ("agreement","agreement_no_assay"), "unexpected policy")
            d=policy.decide(prior,key,seen,measure=arm=="agreement")
        choices=d["choices"]
        info={"possible":choices, "signal":None, "values":d.get("net_value",{}),
              "support":d["support"],"cue":seen["camera"]}
        if d["action"]=="measure":
            label=lab.assay(d["request"])
            info["signal"]=label
            events.append("measure_"+d["request"])
            choices=d["after"][label]["choices"]
            info["changed"]=d["choices"]!=choices
        info["filtered"]=choices
        if not choices:
            events.append("stop")
            break
        remaining={program:k for program,k in remaining.items() if k in choices}
        require(remaining, "nonempty forecast lost its candidates")
        history.append(f"{src} passed simulation. Alternate-world video: {seen['camera']}. "
                       f"Pixels every 0.5 s: {seen['track_px'][::4][:10]}. Use a feasible recovery.")
    if len(lab.tried)==2:
        events.append("reprogram" if chassis(lab.tried[0])==chassis(lab.tried[1]) else "revise")
    success=bool(lab.winner)
    usage=[generator.cache[k] for k in calls]
    return {"arm":arm,"seed":seed,"level":1,"menu":sorted(common.values()),
            "tries":lab.tried,"success":success,"chassis":len(lab.chassis),
            "wasted_chassis":len(lab.chassis)-int(success),"actions":events,"advice":info,
            "cost":lab.cost,"requests":int(lab.requested),"waste":len(lab.tried)-int(success),
            "utility":SCORE*success-lab.cost,"experiments":len(lab.tried),
            "model_calls":calls,"official_checks":checks,
            "prompt_tokens":sum(v["prompt_tokens"] for v in usage),
            "eval_runs":sum(v["eval_runs"] for v in usage),
            "logical_inference_s":round(sum(v["wall_s"] for v in usage),3)}


def evaluate(oracle,generator,folder):
    codes,cases=library(folder/"programs")
    bank=read(STUDY/"decision-bank.json")["prior"]
    worlds,readouts=cells()
    require(set(oracle)==set(worlds),"coverage error")
    episodes=[]
    for name,world in sorted(oracle.items()):
        cell,seed=name.split("/")
        for arm in ALL:
            lab=Bench(world,readouts[name])
            runner=run_episode if arm in ARMS else guarded
            ep=runner(arm,int(seed),codes,cases,generator,lab,bank)
            # Counterfactual labels are used after the policy returns and only in simulation.
            attainable=any(w["passed"] for w in world.values())
            ep["missed_rescue"]=int(attainable and not ep["success"])
            ep["attainable"]=attainable
            ep["bench"]=cell
            require(ep["cost"]<=2.30001 and len(ep["model_calls"])<=4,"cap exceeded")
            episodes.append(ep)
        block=episodes[-len(ALL):]
        require(len({x["model_calls"][0] for x in block})==1 and len({x["tries"][0] for x in block})==1,
                "first build mismatch")
        if generator.live:
            print(name, "completed",len(generator.cache),flush=True)
    by=grouped(episodes,lambda e:e["arm"])
    results={}
    for arm,items in by.items():
        results[arm]={**summarize(items),"attainable":sum(e["attainable"] for e in items),
                      "missed_rescues":sum(e["missed_rescue"] for e in items),
                      "singleton":sum(len(e["advice"].get("filtered",[]))==1 for e in items),
                      "inferences":sum(len(r["model_calls"]) for r in items),
                      "logical_inference_s":round(sum(r["logical_inference_s"] for r in items),3),
                      "invalid_outputs":sum("malformed" in r["actions"] for r in items),
                      "prompt_tokens":sum(r["prompt_tokens"] for r in items),
                      "evaluation_runs":sum(r["eval_runs"] for r in items)}
    draws=defaultdict(list)
    paired={k:grouped(v,lambda r:r["bench"]) for k,v in by.items()}
    for sample in resample(sorted(paired["guard"])):
        for k,v in paired.items():
            if k=="guard":
                continue
            for field in ["success","wasted_chassis","cost","utility","experiments"]:
                delta=[a[field]-b[field] for i in sample for a,b in zip(paired["guard"][i],v[i],strict=True)]
                draws[k+"/"+field].append(sum(delta)/len(delta))
    return {"summary":results,"episodes":episodes,"guard_minus_others":intervals(draws),
            "observations":digest(oracle),"shared_calls":len({c for e in episodes for c in e["model_calls"]})}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    parser.add_argument("--out",type=Path,default=ROOT/"out/rescue")
    args=parser.parse_args()
    out=args.out
    out.mkdir(parents=True,exist_ok=True)
    source=out if args.live else STUDY/"rescue"
    cache=source/"completions.json"
    values=read(cache) if cache.exists() else read(STUDY/"coder/completions.json")
    model=Generator(values,live=args.live)

    def checkpoint(_):
        tmp=save(out/"staging.json",model.cache)
        tmp.replace(cache)
    model.checkpoint=checkpoint
    bank=source/"oracle.json"
    if not bank.exists():
        require(args.live,"missing recorded virtual outcomes")
        controls,_=catalogue(out/"compiled")
        worlds,_=cells()
        cases={}
        for i in range(12):
            batch={k:v for k,v in worlds.items() if k.startswith(f"{i}/")}
            cases.update(generate_bank(controls,batch))
            print("oracle cell",i,flush=True)
        save(bank,cases)
    results=evaluate(read(bank),model,out)
    if args.live:
        used={k for e in results["episodes"] for k in e["model_calls"]}
        save(out/"completions.json",{k:values[k] for k in used})
    else:
        require(results==read(source/"report.json"),"replay drift")
    save(out/"report.json",results)
    for k,r in results["summary"].items():
        print(k,r["successes"],r["wasted_chassis"],r["requests"],r["missed_rescues"],r["total_cost"])


if __name__=="__main__":
    main()
