"""Estimate the value of a second attempt given an observed failure.

Uses only the frozen translation bank, measured camera cue and optional
measurement. It has no access to the prospective rollout or candidate video.
"""
from __future__ import annotations

import math

from .active import chassis, grid, PRICE, SCORE
from .io import require

BINS = {"grip":("low","mid","high"), "speed":("weak","normal","strong")}


def bin_reading(kind, value):
    require(kind in BINS and type(value) in (int,float) and math.isfinite(value)
            and 0 < value < 3, "invalid physical ratio")
    a,b = (.71,.87) if kind=="grip" else (.91,1.035)
    return BINS[kind][0 if value<a else 2 if value>b else 1]


def forecast(first, observed, bank):
    require(observed["camera"] in ("blocked","tip","short","long") and
            type(observed["approach_frame"]) is int and 0<=observed["approach_frame"]<=80,
            "calibrated camera reading required")
    weights={}
    for i,scene in bank.items():
        trace=scene[first]
        if trace["passed"]:
            continue
        same = trace["camera"]==observed["camera"]
        arrival = abs(trace["approach_frame"]-observed["approach_frame"])
        weights[i]=(.25+.75*same)*(.1+.9*math.exp(-min(18,arrival)/4))
    total=sum(weights.values())
    return {i:w/total for i,w in weights.items()}


def menu(allowed, first, belief, bank):
    values,probs={},{}
    for k in allowed:
        if k==first:
            continue
        p=sum(v*bank[i][k]["passed"] for i,v in belief.items())
        cost=PRICE["attempt"]+PRICE["fabricate"]*(chassis(k)!=chassis(first))
        values[k]=SCORE*p-cost
        probs[k]=p
    optimum=max([0.,*values.values()])
    choices=sorted(k for k,v in values.items() if v>0 and v>=optimum-.25)
    return {"value":optimum,"choices":choices,"success":probs}


def weigh(first, belief, bank, kind, signal, prior):
    likelihood={}
    for i,w in belief.items():
        expected=(bank[i][first]["assay"] if kind=="speed" else
                  bin_reading("grip",prior[i][0].grip))
        likelihood[i]=w*(.9 if signal==expected else .05)
    chance=sum(likelihood.values())
    return chance,{i:v/chance for i,v in likelihood.items()}


def decide(allowed, first, observation, bank, *, measure=True):
    require(first in allowed, "first program missing")
    belief=forecast(first,observation,bank)
    if not belief:
        return {"action":"unknown","choices":[],"support":0,
                "reason":"no failed setting in training bank"}
    forecast_menu=menu(allowed,first,belief,bank)
    prior=grid()[0]
    values={}
    counterfactuals={}
    for kind,classes in BINS.items():
        after={}
        expected=0.
        for signal in classes:
            p,new=weigh(first,belief,bank,kind,signal,prior)
            after[signal]=menu(allowed,first,new,bank)
            expected+=p*after[signal]["value"]
        values[kind]=expected-forecast_menu["value"]-PRICE["measure"]
        counterfactuals[kind]=after
    oracle=max(values,key=values.get)
    query=oracle if measure and values[oracle]>1e-9 else None
    return {"action":"measure" if query else "continue" if forecast_menu["choices"] else "stop",
            "support":len(belief),"effective_worlds":1/sum(v*v for v in belief.values()),
            "request":query, "net_value":values, **forecast_menu,
            "after":counterfactuals[query] if query else {}}
