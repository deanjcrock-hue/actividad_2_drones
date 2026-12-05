"""Genera cuatro mapas sintéticos reproducibles; su factibilidad se verifica en el benchmark."""
import json
from pathlib import Path
from random import Random

from common import inside


def generate() -> None:
    """Genera y guarda las cuatro instancias con semillas fijas."""
    root = Path(__file__).parent / 'instances'
    root.mkdir(exist_ok=True)
    for n in (10, 15, 20, 25):
        rng = Random(1700 + n)
        polygons = [[[-4, -2], [-2, -2], [-2, 1], [-4, 1]],
                    [[1, 2], [3, 2], [3, 4], [1, 4]],
                    [[2, -4], [4, -4], [4, -2], [2, -2]]]
        hub = {'xy': [0, 0], 'station': True}
        rest = []
        while len(rest) < n:
            xy = [round(rng.uniform(-10, 10), 4), round(rng.uniform(-10, 10), 4)]
            # Descarto los puntos prohibidos o demasiado cerca de otro vertice.
            if any(inside(xy, polygon) for polygon in polygons):
                continue
            if any((xy[0] - vertex['xy'][0]) ** 2 + (xy[1] - vertex['xy'][1]) ** 2 < 1.6
                   for vertex in [hub] + rest):
                continue
            rest.append({'xy': xy, 'station': len(rest) % 3 != 1})
        rng.shuffle(rest)
        data = {
            'name': f'N{n}', 'capacity': 2300, 'vertices': [hub] + rest,
            'no_fly': polygons,
            'sensitive': [{'xy': [4, 3], 'radius': 1.5, 'weight': 12},
                          {'xy': [-5, 3], 'radius': 1.7, 'weight': 10},
                          {'xy': [1, -5], 'radius': 1.6, 'weight': 11}],
        }
        (root / f'n{n}.json').write_text(json.dumps(data, indent=2), encoding='utf8')


if __name__ == '__main__':
    generate()
