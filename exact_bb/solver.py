"""Branch-and-bound multiobjetivo; exacto al agotar el árbol, anytime si se limita."""
from common import insert, dominates, Solution
from geo_heuristic.solver import solve as initial


def solve(g,seed=0,budget=150000):
    front,_=initial(g,seed)
    n=g.n; full=(1<<n)-1; visited=pruned=0; stopped=False
    # Cada vértice restante y el actual deben aportar una salida.
    mins=[]
    for row in g.edges:
        edges=[w for w in row if w]
        if not edges: return [],{'nodes':0,'pruned':0,'complete':True}
        mins.append(tuple(min(w[k] for w in edges) for k in range(3)))
    sums=tuple(sum(mins[i][k] for i in range(1,n+1)) for k in range(3))
    ordered=[sorted((j for j in range(1,n+1) if row[j]),key=lambda j:(row[j][0]/g.scale[0]+row[j][1]/g.scale[1],j)) for row in g.edges]
    path=[]
    def dfs(i,mask,d,r,state,rem):
        nonlocal visited,pruned,stopped
        if budget is not None and visited>=budget:
            stopped=True; return
        visited+=1
        if not mask:
            s=g.evaluate(path)
            if s: insert(front,s)
            return
        lb=(d+mins[i][0]+rem[0],r+mins[i][1]+rem[1],max(state[3],(state[0]+mins[i][2]+rem[2]-1)//g.capacity))
        if any(t.values==lb or dominates(t.values,lb) for t in front):
            pruned+=1; return
        for j in ordered[i]:
            bit=1<<(j-1)
            if not mask&bit: continue
            w=g.edges[i][j]; nxt=g.advance(state,j,w[2])
            if nxt is None: pruned+=1; continue
            path.append(j)
            dfs(j,mask^bit,d+w[0],r+w[1],nxt,tuple(rem[k]-mins[j][k] for k in range(3)))
            path.pop()
            if stopped: return
    dfs(0,full,0,0,(0,0,0,0),sums)
    return front,{'nodes':visited,'pruned':pruned,'complete':not stopped}
