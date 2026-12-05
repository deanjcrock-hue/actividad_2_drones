"""Genera cuatro mapas sintéticos reproducibles; su factibilidad se verifica en el benchmark."""
from random import Random
from pathlib import Path
import json


def generate():
    root=Path(__file__).parent/'instances'; root.mkdir(exist_ok=True)
    for n in (10,15,20,25):
        rng=Random(1700+n)
        polygons=[[[-4,-2],[-2,-2],[-2,1],[-4,1]],[[1,2],[3,2],[3,4],[1,4]],[[2,-4],[4,-4],[4,-2],[2,-2]]]
        from common import inside
        hub={'xy':[0,0],'station':True}; rest=[]
        while len(rest)<n:
            xy=[round(rng.uniform(-10,10),4),round(rng.uniform(-10,10),4)]
            if any(inside(xy,p) for p in polygons): continue
            if any((xy[0]-v['xy'][0])**2+(xy[1]-v['xy'][1])**2<1.6 for v in [hub]+rest): continue
            rest.append({'xy':xy,'station':len(rest)%3!=1})
        rng.shuffle(rest)
        data={'name':f'N{n}','capacity':2300,'vertices':[hub]+rest,
              'no_fly':polygons,
              'sensitive':[{'xy':[4,3],'radius':1.5,'weight':12},{'xy':[-5,3],'radius':1.7,'weight':10},{'xy':[1,-5],'radius':1.6,'weight':11}]}
        (root/f'n{n}.json').write_text(json.dumps(data,indent=2),encoding='utf8')

if __name__=='__main__': generate()
