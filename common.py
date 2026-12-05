"""Modelo compartido: visibilidad, batería y archivo de Pareto (minimización)."""
import json
from math import hypot, ceil, atan2
from dataclasses import dataclass

EPS = 1e-9


def orientation(a, b, c):
    # Determinante 2D: signo del giro respecto a AB.
    v = (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    return (v > EPS) - (v < -EPS)


def on_segment(a, b, p):
    return orientation(a,b,p)==0 and all(min(a[k],b[k])-EPS <= p[k] <= max(a[k],b[k])+EPS for k in (0,1))


def intersects(a,b,c,d):
    o1,o2,o3,o4 = orientation(a,b,c),orientation(a,b,d),orientation(c,d,a),orientation(c,d,b)
    return (o1*o2<0 and o3*o4<0) or any((on_segment(a,b,c),on_segment(a,b,d),on_segment(c,d,a),on_segment(c,d,b)))


def inside(p, polygon):
    hit = False
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        if on_segment(a,b,p): return True
        if (a[1]>p[1]) != (b[1]>p[1]):
            x = a[0]+(p[1]-a[1])*(b[0]-a[0])/(b[1]-a[1])
            if x>p[0]: hit = not hit
    return hit


def visible(a,b,polygons):
    return not any(inside(a,p) or inside(b,p) or any(intersects(a,b,c,d) for c,d in zip(p,p[1:]+p[:1])) for p in polygons)


def point_segment(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy)))
    return hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)


@dataclass(frozen=True)
class Solution:
    route: tuple
    values: tuple
    charges: tuple
    energy: int


class Graph:
    def __init__(self, data):
        self.data=data
        self.points=[tuple(p['xy']) for p in data['vertices']]
        self.n=len(self.points)-1
        self.stations={i for i,p in enumerate(data['vertices']) if p['station'] and i!=0}
        self.capacity=data['capacity']  # unidades enteras de energía
        polygons=data['no_fly']
        if self.n<2 or self.capacity<=0 or len(set(self.points))!=len(self.points):
            raise ValueError('Instancia no válida')
        if any(inside(p,z) for p in self.points for z in polygons):
            raise ValueError('Vértice dentro de zona no-fly')
        self.edges=[[None]*(self.n+1) for _ in self.points]
        for i,a in enumerate(self.points):
            for j,b in enumerate(self.points):
                if i==j or not visible(a,b,polygons): continue
                d=hypot(a[0]-b[0],a[1]-b[1])
                # Riesgo sintético de proximidad a zonas sensibles, no probabilidad.
                exposure=sum(z['weight']/(1+(point_segment(z['xy'],a,b)/z['radius'])**2) for z in data['sensitive'])
                east=(b[0]-a[0])/d
                w=(round(1000*d),round(1000*d*(0.1+exposure)*(1+0.12*east)),ceil(100*d*(1+0.20*east)))
                if w[2]<=self.capacity: self.edges[i][j]=w
        self.scale=tuple(max(1,(self.n+1)*max((w[k] for row in self.edges for w in row if w),default=1)) for k in range(3))

    @classmethod
    def load(cls,path):
        with open(path,encoding='utf8') as f: return cls(json.load(f))

    def advance(self, state, j, energy):
        """Carga completa lo más tarde posible, antes de superar capacidad.
        Estado: consumo acumulado, consumo al cargar, última estación visitada,
        y número de recargas. La estación candidata siempre es alcanzable.
        """
        total,last,station,count=state
        total+=energy
        if total-last>self.capacity:
            if station<=last or total-station>self.capacity: return None
            last=station; count+=1
        if j in self.stations: station=total
        return total,last,station,count

    def evaluate(self, route):
        if len(route)!=self.n or set(route)!=set(range(1,self.n+1)): return None
        state=(0,0,0,0); dist=risk=0; charges=[]; candidate=None
        for i,j in zip((0,)+tuple(route),tuple(route)+(0,)):
            w=self.edges[i][j]
            if w is None: return None
            nxt=self.advance(state,j,w[2])
            if nxt is None: return None
            if nxt[3]>state[3]: charges.append(candidate)
            if j in self.stations: candidate=j
            state=nxt; dist+=w[0]; risk+=w[1]
        return Solution(tuple(route),(dist,risk,state[3]),tuple(charges),state[0])


def dominates(a,b):
    return a!=b and a[0]<=b[0] and a[1]<=b[1] and a[2]<=b[2]


def insert(front,s):
    if s is None or any(t.values==s.values or dominates(t.values,s.values) for t in front): return
    front[:]=[t for t in front if not dominates(s.values,t.values)]
    front.append(s)


def score(g,s,weights):
    return sum(a*b/c for a,b,c in zip(s.values,weights,(g.scale[0],g.scale[1],g.n)))
