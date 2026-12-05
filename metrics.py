"""Métricas exactas para conjuntos finitos en tres objetivos."""
from itertools import combinations
from math import dist

def normalize(values, low, high):
    return tuple((v-a)/(b-a) if b>a else 0. for v,a,b in zip(values,low,high))

def area2(points, ref):
    ys=sorted(set(p[0] for p in points)|{ref[0]}); area=0.
    for a,b in zip(ys,ys[1:]):
        z=min((p[1] for p in points if p[0]<=a),default=ref[1]); area+=(b-a)*(ref[1]-z)
    return area

def hypervolume(points, ref=(1.1,1.1,1.1)):
    if not points: return 0.
    xs=sorted(set(p[0] for p in points)|{ref[0]}); vol=0.
    for a,b in zip(xs,xs[1:]):
        vol+=(b-a)*area2([(p[1],p[2]) for p in points if p[0]<=a],ref[1:])
    return vol

def diversity(points):
    pairs=list(combinations(points,2))
    return sum(dist(a,b) for a,b in pairs)/len(pairs) if pairs else 0.
