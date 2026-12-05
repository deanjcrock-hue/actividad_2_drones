"""Recocido simulado multiarranque: conserva un archivo no dominado global."""
from random import Random
from math import exp
from common import Graph, insert, score
from geo_heuristic.solver import solve as initial

T_START = .012
T_END = .00012
STEPS = 2200
WEIGHTS = ((.8, .1, .1), (.1, .8, .1), (.1, .1, .8), (.45, .45, .1),
           (.34, .33, .33), (.6, .15, .25), (.15, .6, .25))


def neighbor(route: tuple[int, ...], rng: Random) -> list[int]:
    """Genera una ruta vecina por intercambio, inversión o reinserción."""
    # Hago una copia para no modificar la ruta que tengo guardada.
    candidate = list(route)
    i, j = sorted(rng.sample(range(len(candidate)), 2))
    operation = rng.randrange(3)
    if operation == 0:
        candidate[i], candidate[j] = candidate[j], candidate[i]
    elif operation == 1:
        candidate[i:j + 1] = reversed(candidate[i:j + 1])
    else:
        if rng.randrange(2):
            i, j = j, i
        candidate.insert(j, candidate.pop(i))
    return candidate


def solve(g: Graph, seed: int = 0, steps: int = STEPS) -> tuple:
    """Aplica recocido simulado para distintas ponderaciones de los objetivos."""
    rng = Random(seed)
    front, _ = initial(g, seed)
    feasible = accepted = 0
    if not front:
        return front, {'attempts': 0, 'feasible': 0, 'accepted': 0, 'complete': False}
    for weights in WEIGHTS:
        current = min(front, key=lambda solution: score(g, solution, weights))
        cost = score(g, current, weights)
        for step in range(steps):
            temperature = T_START * (T_END / T_START) ** (step / max(1, steps - 1))
            route = neighbor(current.route, rng)
            solution = g.evaluate(route)
            if solution is None:
                continue
            feasible += 1
            insert(front, solution)
            new_cost = score(g, solution, weights)
            delta = new_cost - cost
            # Acepto a veces una ruta peor para no quedarme en un óptimo local.
            if delta <= 0 or rng.random() < exp(-delta / temperature):
                current, cost = solution, new_cost
                accepted += 1
    # Guardo las aceptaciones para poder analizar el comportamiento del recocido.
    return front, {'attempts': len(WEIGHTS) * steps, 'feasible': feasible,
                   'accepted': accepted, 'complete': False}
