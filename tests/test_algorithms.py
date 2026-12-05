"""Pruebas independientes de geometría, energía, Pareto y exactitud."""
import itertools
import unittest
from pathlib import Path
from common import Graph,inside,intersects,visible,dominates,insert,Solution
from exact_bb.solver import solve as bb
from geo_heuristic.solver import solve as geo
from metaheuristic.solver import solve as sa
from metrics import hypervolume,diversity
from run import verify
ROOT=Path(__file__).resolve().parents[1]


def exhaustive_charge(g,route):
    """Oráculo independiente: prueba todos los subconjuntos de estaciones."""
    seq=(0,)+tuple(route)+(0,); ws=[g.edges[i][j] for i,j in zip(seq,seq[1:])]
    if None in ws: return None
    options=[i for i in route if i in g.stations]
    for k in range(len(options)+1):
        for charges in itertools.combinations(options,k):
            spent=0; good=True
            for j,w in zip(seq[1:],ws):
                spent+=w[2]
                if spent>g.capacity: good=False; break
                if j in charges: spent=0
            if good: return k
    return None


class Tests(unittest.TestCase):
    def test_geometry(self):
        p=[(0,0),(4,0),(4,4),(0,4)]
        self.assertTrue(intersects((0,0),(4,4),(0,4),(4,0)))
        self.assertTrue(intersects((0,0),(4,0),(2,0),(6,0)))
        self.assertFalse(intersects((0,0),(1,0),(2,0),(3,0)))
        self.assertTrue(intersects((0,0),(1,1),(1,1),(2,0)))
        self.assertTrue(inside((2,2),p)); self.assertTrue(inside((0,0),p)); self.assertFalse(inside((5,2),p))
        self.assertFalse(visible((-1,2),(5,2),[p])); self.assertFalse(visible((-1,0),(5,0),[p])); self.assertFalse(visible((1,1),(2,2),[p])); self.assertTrue(visible((-1,-1),(5,-1),[p]))

    def test_pareto_hv(self):
        f=[]
        for v in [(2,3,1),(1,3,1),(1,3,1),(3,1,1),(3,3,3)]: insert(f,Solution((),v,(),0))
        self.assertEqual({s.values for s in f},{(1,3,1),(3,1,1)})
        self.assertFalse(dominates((1,1,1),(1,1,1)))
        self.assertAlmostEqual(hypervolume([(0,0,0)],(1,1,1)),1)
        self.assertAlmostEqual(hypervolume([(0,.5,0),(.5,0,0)],(1,1,1)),.75)
        self.assertAlmostEqual(hypervolume([(0,.5,.5),(.5,0,.5),(.5,.5,0)],(1,1,1)),.5)
        self.assertEqual(diversity([(0,0,0)]),0)
        self.assertAlmostEqual(diversity([(0,0,0),(1,1,1)]),3**.5)

    def test_battery_oracle(self):
        # Contrasta rutas de todos los tamaños con enumeración de paradas en casos pequeños.
        from random import Random
        rng=Random(55); g=Graph.load(ROOT/'instances/n10.json')
        # Generar permutaciones sin sesgo y rutas factibles de las tres técnicas.
        routes=[rng.sample(range(1,11),10) for _ in range(150)]
        for fn in (geo,bb,sa): routes.extend(s.route for s in fn(g)[0])
        for route in routes:
            sol=g.evaluate(route); expected=exhaustive_charge(g,route)
            self.assertEqual(None if sol is None else sol.values[2],expected)

    def test_exact_n10(self):
        # Enumeración independiente de todos los circuitos visibles; sin cotas de objetivos.
        g=Graph.load(ROOT/'instances/n10.json'); values=set(); visits=0
        def enum(i,remaining,path):
            nonlocal visits
            if not remaining:
                if g.edges[i][0]:
                    visits+=1; s=g.evaluate(path)
                    if s: values.add(s.values)
                return
            for j in remaining:
                if g.edges[i][j]: enum(j,remaining-{j},path+[j])
        enum(0,set(range(1,11)),[])
        expected=set()
        for v in sorted(values):
            if not any(dominates(w,v) for w in expected): expected.add(v)
        front,info=bb(g); self.assertTrue(info['complete']); self.assertEqual(expected,{s.values for s in front})
        print(f'\nOráculo N10: {visits} circuitos visibles, {len(values)} vectores factibles, {len(expected)} no dominados.')

    def test_reproducibility_and_budget(self):
        g=Graph.load(ROOT/'instances/n10.json'); self.assertEqual(sa(g,123),sa(g,123))
        front,info=bb(g,budget=1); self.assertFalse(info['complete']); verify(g,front)
        self.assertIsNone(g.evaluate([1]*10))

if __name__=='__main__': unittest.main()
