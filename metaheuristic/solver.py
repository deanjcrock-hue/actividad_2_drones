"""Recocido simulado multiarranque: conserva un archivo no dominado global."""
from random import Random
from math import exp
from common import insert,score
from geo_heuristic.solver import solve as initial

WEIGHTS=((.8,.1,.1),(.1,.8,.1),(.1,.1,.8),(.45,.45,.1),(.34,.33,.33),(.6,.15,.25),(.15,.6,.25))


def solve(g,seed=0,steps=2200):
    rng=Random(seed); front,_=initial(g,seed); feasible=accepted=0
    if not front: return front,{'attempts':0,'feasible':0,'accepted':0,'complete':False}
    for weights in WEIGHTS:
        current=min(front,key=lambda s:score(g,s,weights)); cost=score(g,current,weights)
        for k in range(steps):
            t=.012*(.00012/.012)**(k/max(1,steps-1))
            route=list(current.route); i,j=sorted(rng.sample(range(g.n),2)); op=rng.randrange(3)
            if op==0: route[i],route[j]=route[j],route[i]
            elif op==1: route[i:j+1]=reversed(route[i:j+1])
            else:
                if rng.randrange(2): i,j=j,i
                route.insert(j,route.pop(i))
            s=g.evaluate(route)
            if s is None: continue
            feasible+=1; insert(front,s)
            new=score(g,s,weights); delta=new-cost
            if delta<=0 or rng.random()<exp(-delta/t):
                current,cost=s,new; accepted+=1
    return front,{'attempts':len(WEIGHTS)*steps,'feasible':feasible,'accepted':accepted,'complete':False}
