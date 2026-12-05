"""Heurística de visibilidad: candidatos angulares y vecino factible ponderado."""
from math import atan2
from common import Graph, Weights, insert

WEIGHTS = ((1, 0, 0), (0, 1, 0), (0, 0, 1), (.5, .5, 0), (.5, 0, .5),
           (0, .5, .5), (.34, .33, .33), (.8, .1, .1), (.1, .8, .1), (.1, .1, .8))


def greedy_route(g: Graph, first: int, weights: Weights) -> list[int] | None:
    """Construye una ruta voraz desde un primer destino y unos pesos."""
    weight = g.edges[0][first]
    if not weight:
        return None
    state = g.advance((0, 0, 0, 0), first, weight[2])
    route = [first]
    remaining = set(range(1, g.n + 1)) - {first}
    while remaining:
        origin = route[-1]
        candidates = []
        for destination in sorted(remaining):
            edge = g.edges[origin][destination]
            if not edge or (len(remaining) == 1 and not g.edges[destination][0]):
                continue
            next_state = g.advance(state, destination, edge[2])
            if next_state is None:
                continue
            # Cojo el coste de cada opción y lo pondero para elegir la mejor.
            cost = sum(value * weight / scale for value, weight, scale in zip(edge, weights, g.scale))
            candidates.append((cost, destination, next_state))
        if not candidates:
            break
        _, destination, state = min(candidates)
        route.append(destination)
        remaining.remove(destination)
    return route if not remaining else None


def solve(g: Graph, seed: int = 0) -> tuple:
    """Genera candidatos angulares y voraces y conserva los no dominados."""
    front = []
    attempts = 0
    # Ordeno los destinos alrededor del centro geométrico y pruebo los dos sentidos.
    cx = sum(point[0] for point in g.points) / len(g.points)
    cy = sum(point[1] for point in g.points) / len(g.points)
    angular = sorted(range(g.n + 1), key=lambda i: atan2(g.points[i][1] - cy, g.points[i][0] - cx))
    hub_index = angular.index(0)
    angular = angular[hub_index + 1:] + angular[:hub_index]
    for route in (angular, angular[::-1]):
        insert(front, g.evaluate(route))
        attempts += 1
    # Pruebo cada primer destino con distintas combinaciones de pesos.
    for weights in WEIGHTS:
        for first in range(1, g.n + 1):
            attempts += 1
            route = greedy_route(g, first, weights)
            if route is not None:
                insert(front, g.evaluate(route))
    return front, {'attempts': attempts, 'complete': False}
