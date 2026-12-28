"""Active diagnosis and reprogramming with a finite physics ensemble.

All measurement values in this experiment come from simulated worlds.
A live campaign must supply its own bench observations.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from random import Random

from .design import Build, draft, inspect
from .evidence import SPLIT
from .evaluate import ARMS, compare_policies, grouped, intervals, resample, totals
from .experiments import approved, generate_bank, posterior, updated
from .io import ROOT, STUDY, digest, read, require, save, sha
from .judge import check_binding
from .physics import Conditions, terrain
from .search import projected

VARIANTS = (*ARMS, "no_assay", "no_update")
PRICE = {"fabricate": .8, "attempt": .2, "measure": .10}
SCORE = 5.
BINS = ("weak", "normal", "strong")


def catalogue(folder):
    """The same executable structural grammar and verifier for all arms."""
    folder = Path(folder)
    controls = approved(folder)
    task = read(ROOT / "examples/task.json")
    checks = read(STUDY / "diversity-verdicts.json")["verdicts"]
    rejected = []
    for i, spec in enumerate(read(STUDY / "diversity.json")):
        build = Build("pair", spec["width"], spec["gear"])
        key = f"{build.key}-d{i}"
        commands = [{"t":t, "motor":"all", "level":level} for t,level in spec["events"]]
        path = draft(build, commands, 25, folder/(key+".json"))
        v = check_binding(checks[key], path, "ramp", 1)
        require(inspect(path, task)["ok"], "hardware failed current rules")
        if not v["passed"]:
            require(all(not c.get("error") for c in [v["plain"], *v["nudges"]]), "unknown official verdict")
            rejected.append(key)
            continue
        m = projected(path, build)
        controls[key] = {"program": commands, "model": m, "course": terrain("ramp", 1, m, 25),
                         "sha256": sha(path), "width": build.wheelbase_mm, "phase": "d"+str(i),
                         "official_s": v["plain"]["time_s"]}
    require(len(controls)+len(rejected) == 16, "candidate drift")
    return controls, rejected


def grid():
    rng = Random(172391)
    prior = {str(i): (Conditions(grip=rng.uniform(.58,1.03), power=rng.uniform(.76,1.14),
                                drag=rng.uniform(.018,.062), delay=rng.uniform(0,.115),
                                shift=rng.uniform(-.005,.005)), 0., 0.) for i in range(64)}
    test, readouts = {}, {}
    for i, grip in enumerate((.62,.74,.86,.98)):
        for j, power in enumerate((.80,.90,1.,1.1)):
            for seed in SPLIT["seeds"]:
                name = f"{i}/{j}/{seed}"
                rng = Random("active-grid-1/"+name)
                condition = Conditions(grip=grip+rng.uniform(-.018,.018), power=power+rng.uniform(-.018,.018),
                                       drag=rng.uniform(.02,.065), shift=rng.uniform(-.007,.007),
                                       delay=rng.uniform(0,.12))
                test[name] = condition, rng.uniform(0,.0025), rng.uniform(-.035,0)
                truth = "weak" if condition.power < .91 else "strong" if condition.power > 1.035 else "normal"
                readouts[name] = truth if rng.random() >= .1 else rng.choice([v for v in BINS if v != truth])
    return prior, test, readouts


def chassis(key):
    return key.rsplit("-",1)[0]


def utility_choice(menu, first, belief, bank):
    """A first visit consumes a chassis. An additional program on it is a cheaper experiment."""
    best_key, best_value = None, 0.
    for k in menu:
        if k == first:
            continue
        chance = sum(w*bank[i][k]["passed"] for i,w in belief.items())
        price = PRICE["attempt"] + PRICE["fabricate"] * (chassis(k) != chassis(first))
        value = SCORE*chance-price
        if value > best_value+1e-12:
            best_key, best_value = k, value
    return best_key, best_value


def advise(menu, bank, first, observation, *, allow_update=True, allow_assay=True):
    """Price the extra observation by averaging over all possible readings before seeing it."""
    belief = posterior(bank, observation, first) if allow_update else dict.fromkeys(bank, 1/len(bank))
    candidate, value = utility_choice(menu, first, belief, bank)
    contingent, expected = {}, 0.
    if allow_update and allow_assay:
        for label in BINS:
            p,weights = updated(belief, bank, first, label)
            choice,conditional = utility_choice(menu, first, weights, bank)
            contingent[label] = choice
            expected += p*conditional
    gain = max(0., expected-value)
    return {"observe": gain > PRICE["measure"] + 1e-12, "default":candidate,
            "after":contingent, "information_value": gain, "expected_utility":value,
            "effective_worlds":1/sum(w*w for w in belief.values())}


def direct(menu, controls, first, tag):
    """A direct camera-conditioned control edit with no simulator update."""
    def drive(k):
        commands = controls[k]["program"]
        return sum((b["t"]-a["t"])*a["level"] for a,b in zip(commands, commands[1:]))

    def distance(k):
        change = drive(k)-drive(first)
        same = chassis(k)==chassis(first)
        if tag == "tip":
            return controls[k]["width"], -abs(change)
        if tag == "long":
            return -change, same
        if tag == "blocked":
            return not same, change
        return change, same
    return max((key for key in menu if key != first), key=distance)


class Experiment:
    def __init__(self, readings, measurement):
        self.readings = readings
        self.measurement = measurement
        self.tried = []
        self.chassis = set()
        self.winner = None
        self.requested = False
        self.cost = 0.

    def run(self, key):
        require(not self.winner and len(self.tried) < 2 and key not in self.tried, "ineligible attempt")
        self.cost += PRICE["attempt"] + (chassis(key) not in self.chassis) * PRICE["fabricate"]
        self.tried.append(key)
        self.chassis.add(chassis(key))
        row = self.readings[key]
        if row["passed"]:
            self.winner = key
        return {k:row[k] for k in ("passed","camera","approach_frame","track_px")}

    def measure(self):
        require(not self.requested and not self.winner and len(self.tried)==1, "no measurement credit")
        self.requested = True
        self.cost += PRICE["measure"]
        return self.measurement


def episode(arm, seed, controls, bank, lab):
    require(arm in VARIANTS, "unknown arm")
    menu = sorted(controls)
    Random(seed).shuffle(menu)
    active = arm not in ("upstream", "direct")
    first = menu[0]
    if active:
        first = max(menu, key=lambda k: sum(r[k]["passed"] for r in bank.values()))
    obs = lab.run(first)
    events, info = [], {}
    if not obs["passed"]:
        if arm == "upstream":
            candidate = menu[1]
        elif arm == "direct":
            candidate = direct(menu, controls, first, obs["camera"])
        else:
            info = advise(menu, bank, first, obs, allow_update=arm!="no_update", allow_assay=arm=="learned")
            candidate = info["default"]
            if info["observe"]:
                events.append("measure")
                reading = lab.measure()
                candidate = info["after"][reading]
                info.update(reading=reading, changed=candidate != info["default"])
        if candidate is None:
            events.append("stop")
        else:
            same = chassis(candidate)==chassis(first)
            if same:
                events.append("correct_and_reprogram" if active and arm!="no_update" else "reprogram")
            else:
                events.append("revise")
            lab.run(candidate)
    require(lab.cost <= 2.30+1e-8, "cost cap")
    hits = int(lab.winner is not None)
    return {"arm":arm, "seed":seed, "level":1, "menu":menu, "tries":lab.tried, "actions":events,
            "experiments":len(lab.tried), "success":bool(hits), "waste":len(lab.tried)-hits,
            "chassis":len(lab.chassis), "wasted_chassis":len(lab.chassis)-hits,
            "cost":lab.cost, "requests":int(lab.requested), "utility":SCORE*hits-lab.cost, "advice":info}


def summarize(items):
    y = totals(items)
    return {**y, "new_chassis":sum(r["chassis"] for r in items),
            "wasted_chassis":sum(r["wasted_chassis"] for r in items),
            "actions":dict(Counter(k for r in items for k in r["actions"])),
            "mean_utility":sum(r["utility"] for r in items)/len(items),
            "changed_by_assay":sum(r["advice"].get("changed", False) for r in items)}


def replay(oracle):
    bank, test, readouts = oracle["prior"], oracle["test"], oracle["readouts"]
    controls = oracle["controls"]
    trials = []
    for name, readings in sorted(test.items()):
        cell, seed = name.rsplit("/",1)
        for arm in VARIANTS:
            e = episode(arm, int(seed), controls, bank, Experiment(readings, readouts[name]))
            trials.append({"bench":cell, **e})
    basic = compare_policies([r for r in trials if r["arm"] in ARMS])
    by = grouped(trials, lambda r:r["arm"])
    report = {k:summarize(v) for k,v in by.items()}
    packed = {k:grouped(v, lambda row:row["bench"]) for k,v in by.items()}
    draws = {}
    for sample in resample(sorted(packed["upstream"])):
        for arm in VARIANTS:
            if arm == "learned":
                continue
            for key in ("wasted_chassis","success","utility","cost"):
                delta = [x[key]-y[key] for g in sample for x,y in zip(packed["learned"][g],packed[arm][g],strict=True)]
                draws.setdefault("learned_minus_"+arm+"/"+key,[]).append(sum(delta)/len(delta))
    return {**basic, "summary":report, "paired_intervals":intervals(draws), "episodes":trials,
            "oracle_digest":digest(oracle), "unique_simulations": (len(bank)+len(test))*len(controls),
            "ceiling":{"programs":16, "official_runs":48, "prior_runs":len(bank)*len(controls),
                       "attempts":2, "measurements":1, "cost":2.30}}


def run(folder):
    controls, rejected = catalogue(folder/"templates")
    prior, test, readouts = grid()
    output = {"controls":controls, "rejected":rejected,"readouts":readouts}
    for phase, environments in (("prior", prior), ("test", test)):
        # Bound memory for position traces and keep complete rows together.
        output[phase] = {}
        labels = sorted(environments)
        for i in range(0,len(labels),8):
            batch = {k:environments[k] for k in labels[i:i+8]}
            output[phase].update(generate_bank(controls, batch))
            print(phase,i+len(batch),len(labels),flush=True)
        save(folder/f"{phase}.json", output[phase])
    save(folder/"oracle.json",output)
    report = replay(output)
    save(folder/"active.json",report)
    print(report["summary"])


if __name__ == "__main__":
    run(ROOT / "out/active")
