"""Heurística de visibilidad: candidatos angulares y vecino factible ponderado."""
from math import atan2
from common import insert

WEIGHTS=((1,0,0),(0,1,0),(0,0,1),(.5,.5,0),(.5,0,.5),(0,.5,.5),(.34,.33,.33),(.8,.1,.1),(.1,.8,.1),(.1,.1,.8))


def solve(g,seed=0):
    front=[]; attempts=0
    # Orden angular alrededor del centro geométrico, en ambos sentidos.
    cx=sum(p[0] for p in g.points)/len(g.points); cy=sum(p[1] for p in g.points)/len(g.points)
    angular=sorted(range(g.n+1),key=lambda i:atan2(g.points[i][1]-cy,g.points[i][0]-cx))
    k=angular.index(0); angular=angular[k+1:]+angular[:k]
    for r in (angular,angular[::-1]):
        insert(front,g.evaluate(r)); attempts+=1
    # Se prueba cada primer destino visible y diferentes preferencias.
    for weights in WEIGHTS:
        for first in range(1,g.n+1):
            attempts+=1
            w=g.edges[0][first]
            if not w: continue
            state=g.advance((0,0,0,0),first,w[2]); route=[first]; remaining=set(range(1,g.n+1))-{first}
            while remaining:
                i=route[-1]; candidates=[]
                for j in sorted(remaining):
                    edge=g.edges[i][j]
                    if not edge or (len(remaining)==1 and not g.edges[j][0]): continue
                    nxt=g.advance(state,j,edge[2])
                    if nxt is None: continue
                    # Prioriza un coste bajo y, en igualdad, el identificador.
                    cost=sum(a*b/c for a,b,c in zip(edge,weights,g.scale))
                    candidates.append((cost,j,nxt))
                if not candidates: break
                _,j,state=min(candidates); route.append(j); remaining.remove(j)
            if not remaining: insert(front,g.evaluate(route))
    return front,{'attempts':attempts,'complete':False}
