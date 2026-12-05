"""CLI: ejecución de una instancia o benchmark reproducible con cinco réplicas."""
import argparse,csv,json,platform,sys,time,tracemalloc,statistics as st,gc
from pathlib import Path
from dataclasses import asdict
from common import Graph,insert,dominates,visible,Solution
from exact_bb.solver import solve as bb
from geo_heuristic.solver import solve as geo
from metaheuristic.solver import solve as sa
from metrics import normalize,hypervolume,diversity
METHODS={'BB':bb,'GEO':geo,'SA':sa}
ROOT=Path(__file__).parent

def verify(g,front):
    for s in front:
        assert g.evaluate(s.route)==s
        assert not any(dominates(t.values,s.values) for t in front)
        energy=0; d=r=total=0
        for i,j in zip((0,)+s.route,s.route+(0,)):
            assert visible(g.points[i],g.points[j],g.data['no_fly'])
            w=g.edges[i][j]; energy+=w[2]; total+=w[2]; d+=w[0]; r+=w[1]
            assert energy<=g.capacity
            if j in s.charges:
                assert j in g.stations; energy=0
        assert (d,r,len(s.charges))==s.values and total==s.energy

def execute(path,method,seed):
    g=Graph.load(path); front,info=METHODS[method](g,seed)
    return g,front,info

def benchmark(paths,out,reps=5):
    out.mkdir(parents=True,exist_ok=True); raw=[]; summary=[]; unions={}; refs={}
    for path in paths:
        g=Graph.load(path); n=g.n; data=[]; grouped={m:[] for m in METHODS}
        for rep in range(reps):
            order=list(METHODS); order=order[rep%3:]+order[:rep%3]
            for m in order:
                seed=17000+n*10+rep; gc.collect()
                t=time.perf_counter(); graph,front,info=execute(path,m,seed); elapsed=time.perf_counter()-t
                verify(graph,front); assert front, f'Sin solución para {path}, {m}'
                # Segunda ejecución con idéntica semilla: tracemalloc no sesga el tiempo.
                gc.collect(); tracemalloc.start()
                try:
                    _,again,again_info=execute(path,m,seed); _,peak=tracemalloc.get_traced_memory()
                finally: tracemalloc.stop()
                assert front==again and info==again_info
                row={'n':n,'method':m,'rep':rep+1,'seed':seed,'seconds':elapsed,'peak_kib':peak/1024,**info,'front':[asdict(s) for s in front]}
                data.append(row); grouped[m].append(row)
                print(f'N={n} {m} rep={rep+1} {elapsed:.3f}s {peak/1024:.1f} KiB F={len(front)}',flush=True)
        all_values=[s['values'] for row in data for s in row['front']]
        low=tuple(min(x[k] for x in all_values) for k in range(3)); high=tuple(max(x[k] for x in all_values) for k in range(3))
        refs[n]={'low':low,'high':high,'reference':[1.1]*3,'visible_arcs':sum(w is not None for row in g.edges for w in row)}
        for row in data:
            pts=[normalize(s['values'],low,high) for s in row['front']]
            row['hv']=hypervolume(pts); row['diversity']=diversity(pts); row['size']=len(pts)
        raw.extend(data); unions[n]={}
        for m,rows in grouped.items():
            union=[]
            for row in rows:
                for s in row['front']: insert(union,Solution(tuple(s['route']),tuple(s['values']),tuple(s['charges']),s['energy']))
            unions[n][m]=[asdict(s) for s in sorted(union,key=lambda s:s.values)]
            pts=[normalize(s.values,low,high) for s in union]
            summary.append({'n':n,'method':m,'time_mean':st.mean(r['seconds'] for r in rows),'time_sd':st.stdev(r['seconds'] for r in rows) if reps>1 else 0,'peak_mean_kib':st.mean(r['peak_kib'] for r in rows),'peak_max_kib':max(r['peak_kib'] for r in rows),'hv_mean':st.mean(r['hv'] for r in rows),'hv_sd':st.stdev(r['hv'] for r in rows) if reps>1 else 0,'div_mean':st.mean(r['diversity'] for r in rows),'size_mean':st.mean(r['size'] for r in rows),'union_size':len(union),'union_hv':hypervolume(pts),'union_div':diversity(pts),'complete':all(r['complete'] for r in rows),'nodes':rows[0].get('nodes',''),'pruned':rows[0].get('pruned','')})
    (out/'replicates.json').write_text(json.dumps(raw,indent=2),encoding='utf8')
    (out/'fronts.json').write_text(json.dumps(unions,indent=2),encoding='utf8')
    (out/'normalization.json').write_text(json.dumps(refs,indent=2),encoding='utf8')
    with (out/'summary.csv').open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=summary[0].keys()); writer.writeheader(); writer.writerows(summary)
    (out/'environment.json').write_text(json.dumps({'python':sys.version,'platform':platform.platform(),'cpu':platform.processor(),'replicates':reps,'bb_budget':150000,'sa_steps_per_weight':2200},indent=2),encoding='utf8')
    from plots import plot
    plot(out,summary,unions,paths)

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('instances',nargs='*',type=Path); p.add_argument('--benchmark',action='store_true'); p.add_argument('--algorithm',choices=METHODS,default='GEO'); p.add_argument('--seed',type=int,default=17000); p.add_argument('--budget',type=int,default=150000,help='Nodos máximos de BB (0 = sin límite, solo ejecución individual)'); p.add_argument('--out',type=Path,default=ROOT/'results'); a=p.parse_args()
    if a.benchmark: benchmark(a.instances or sorted((ROOT/'instances').glob('*.json')),a.out)
    else:
        if len(a.instances)!=1: p.error('Indique exactamente un archivo de instancia o --benchmark')
        if a.budget<0: p.error('El presupuesto debe ser no negativo')
        g=Graph.load(a.instances[0])
        front,info=bb(g,a.seed,budget=a.budget or None) if a.algorithm=='BB' else METHODS[a.algorithm](g,a.seed)
        verify(g,front)
        print(json.dumps({'algorithm':a.algorithm,'info':info,'front':[asdict(s) for s in front]},indent=2))
if __name__=='__main__': main()
