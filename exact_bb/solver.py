"""Branch-and-bound multiobjetivo; exacto al agotar el árbol, anytime si se limita."""
from common import BatteryState, Graph, Values, dominates, insert
from geo_heuristic.solver import solve as initial

DEFAULT_BUDGET = 150000


def minimum_outgoing(graph: Graph) -> list[Values]:
    """Calcula el mínimo de cada objetivo entre las salidas de cada vértice."""
    min_out = []
    for row in graph.edges:
        edges = [weight for weight in row if weight]
        if not edges:
            return []
        min_out.append(tuple(min(weight[k] for weight in edges) for k in range(3)))
    return min_out


def lower_bound(graph: Graph, min_out: list[Values], origin: int,
                distance: int, risk: int, state: BatteryState,
                remaining: Values) -> Values:
    """Estima una cota inferior de los tres objetivos para completar la ruta."""
    # Sumo la salida mínima del nodo actual y de los que me quedan por visitar.
    # Para las recargas uso la energía mínima y la capacidad de la batería.
    return (
        distance + min_out[origin][0] + remaining[0],
        risk + min_out[origin][1] + remaining[1],
        max(state[3], (state[0] + min_out[origin][2] + remaining[2] - 1) // graph.capacity),
    )


def ordered_destinations(graph: Graph) -> list[list[int]]:
    """Ordena las salidas por distancia y riesgo escalados."""
    return [sorted((j for j in range(1, graph.n + 1) if row[j]),
                   key=lambda j: (row[j][0] / graph.scale[0] + row[j][1] / graph.scale[1], j))
            for row in graph.edges]


def solve(g: Graph, seed: int = 0, budget: int | None = DEFAULT_BUDGET) -> tuple:
    """Busca el frente de Pareto mediante ramificación y poda."""
    front, _ = initial(g, seed)
    n = g.n
    full = (1 << n) - 1
    visited = pruned = 0
    stopped = False
    min_out = minimum_outgoing(g)
    if not min_out:
        return [], {'nodes': 0, 'pruned': 0, 'complete': True}
    sums = tuple(sum(min_out[i][k] for i in range(1, n + 1)) for k in range(3))
    ordered = ordered_destinations(g)
    path = []

    def dfs(origin: int, mask: int, distance: int, risk: int,
            state: BatteryState, remaining: Values) -> None:
        """Explora las continuaciones factibles de la ruta parcial."""
        nonlocal visited, pruned, stopped
        if budget is not None and visited >= budget:
            stopped = True
            return
        visited += 1
        if not mask:
            solution = g.evaluate(path)
            if solution:
                insert(front, solution)
            return
        bound = lower_bound(g, min_out, origin, distance, risk, state, remaining)
        # Si ya tengo una solución igual o mejor que la cota, descarto esta rama.
        if any(solution.values == bound or dominates(solution.values, bound) for solution in front):
            pruned += 1
            return
        for destination in ordered[origin]:
            bit = 1 << (destination - 1)
            if not mask & bit:
                continue
            weight = g.edges[origin][destination]
            next_state = g.advance(state, destination, weight[2])
            if next_state is None:
                pruned += 1
                continue
            path.append(destination)
            dfs(destination, mask ^ bit, distance + weight[0], risk + weight[1],
                next_state, tuple(remaining[k] - min_out[destination][k] for k in range(3)))
            # Quito el último destino para poder probar otra rama del arbol.
            path.pop()
            if stopped:
                return

    dfs(0, full, 0, 0, (0, 0, 0, 0), sums)
    return front, {'nodes': visited, 'pruned': pruned, 'complete': not stopped}
