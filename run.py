"""CLI: ejecución de una instancia o benchmark reproducible con cinco réplicas."""
import argparse
import csv
import gc
import json
import platform
import statistics as st
import sys
import time
import tracemalloc
from dataclasses import asdict
from pathlib import Path

from common import Graph, Solution, dominates, insert, visible
from exact_bb.solver import DEFAULT_BUDGET, solve as bb
from geo_heuristic.solver import solve as geo
from metaheuristic.solver import STEPS, solve as sa
from metrics import diversity, hypervolume, normalize

METHODS = {'BB': bb, 'GEO': geo, 'SA': sa}
ROOT = Path(__file__).parent


def verify(graph: Graph, front: list[Solution]) -> None:
    """Comprueba la factibilidad, los objetivos y la no dominancia del frente."""
    for solution in front:
        assert graph.evaluate(solution.route) == solution
        assert not any(dominates(other.values, solution.values) for other in front)
        energy = distance = risk = total = 0
        # Recorro otra vez la ruta para comprobar las recargas y el consumo.
        for origin, destination in zip((0,) + solution.route, solution.route + (0,)):
            assert visible(graph.points[origin], graph.points[destination], graph.data['no_fly'])
            weight = graph.edges[origin][destination]
            energy += weight[2]
            total += weight[2]
            distance += weight[0]
            risk += weight[1]
            assert energy <= graph.capacity
            if destination in solution.charges:
                assert destination in graph.stations
                energy = 0
        assert (distance, risk, len(solution.charges)) == solution.values and total == solution.energy


def execute(path: Path, method: str, seed: int) -> tuple:
    """Carga una instancia y ejecuta el algoritmo indicado con su semilla."""
    graph = Graph.load(path)
    front, info = METHODS[method](graph, seed)
    return graph, front, info


def measure_replicate(path: Path, method: str, seed: int) -> tuple:
    """Mide tiempo y memoria por separado y comprueba la reproducibilidad."""
    gc.collect()
    start = time.perf_counter()
    graph, front, info = execute(path, method, seed)
    elapsed = time.perf_counter() - start
    verify(graph, front)
    assert front, f'Sin solución para {path}, {method}'
    # Repito la ejecución con la misma semilla para que tracemalloc no altere el tiempo.
    gc.collect()
    tracemalloc.start()
    try:
        _, again, again_info = execute(path, method, seed)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert front == again and info == again_info
    return front, info, elapsed, peak


def run_replicates(path: Path, n: int, reps: int) -> tuple:
    """Ejecuta las réplicas de los tres métodos y agrupa los resultados."""
    data = []
    grouped = {method: [] for method in METHODS}
    for rep in range(reps):
        order = list(METHODS)
        # Cambio el orden en cada réplica para no favorecer siempre al mismo método.
        order = order[rep % 3:] + order[:rep % 3]
        for method in order:
            seed = 17000 + n * 10 + rep
            front, info, elapsed, peak = measure_replicate(path, method, seed)
            row = {
                'n': n, 'method': method, 'rep': rep + 1, 'seed': seed,
                'seconds': elapsed, 'peak_kib': peak / 1024, **info,
                'front': [asdict(solution) for solution in front],
            }
            data.append(row)
            grouped[method].append(row)
            print(f'N={n} {method} rep={rep + 1} {elapsed:.3f}s {peak / 1024:.1f} KiB F={len(front)}', flush=True)
    return data, grouped


def compute_metrics(graph: Graph, data: list[dict]) -> dict:
    """Normaliza los objetivos y añade hipervolumen, diversidad y tamaño."""
    all_values = [solution['values'] for row in data for solution in row['front']]
    low = tuple(min(values[k] for values in all_values) for k in range(3))
    high = tuple(max(values[k] for values in all_values) for k in range(3))
    # Cojo los mínimos y máximos de todas las réplicas para usar una escala común.
    for row in data:
        points = [normalize(solution['values'], low, high) for solution in row['front']]
        row['hv'] = hypervolume(points)
        row['diversity'] = diversity(points)
        row['size'] = len(points)
    return {'low': low, 'high': high, 'reference': [1.1] * 3,
            'visible_arcs': sum(weight is not None for row in graph.edges for weight in row)}


def consolidate_front(rows: list[dict]) -> list[Solution]:
    """Combina las réplicas de un método en un frente no dominado."""
    union = []
    for row in rows:
        for solution in row['front']:
            insert(union, Solution(tuple(solution['route']), tuple(solution['values']),
                                   tuple(solution['charges']), solution['energy']))
    return union


def summarize_method(n: int, method: str, rows: list[dict],
                     union: list[Solution], references: dict, reps: int) -> dict:
    """Resume las medidas de un método y las métricas de su frente conjunto."""
    points = [normalize(solution.values, references['low'], references['high']) for solution in union]
    return {
        'n': n, 'method': method,
        'time_mean': st.mean(row['seconds'] for row in rows),
        'time_sd': st.stdev(row['seconds'] for row in rows) if reps > 1 else 0,
        'peak_mean_kib': st.mean(row['peak_kib'] for row in rows),
        'peak_max_kib': max(row['peak_kib'] for row in rows),
        'hv_mean': st.mean(row['hv'] for row in rows),
        'hv_sd': st.stdev(row['hv'] for row in rows) if reps > 1 else 0,
        'div_mean': st.mean(row['diversity'] for row in rows),
        'size_mean': st.mean(row['size'] for row in rows),
        'union_size': len(union), 'union_hv': hypervolume(points),
        'union_div': diversity(points),
        'complete': all(row['complete'] for row in rows),
        'nodes': rows[0].get('nodes', ''), 'pruned': rows[0].get('pruned', ''),
    }


def write_results(out: Path, raw: list[dict], summary: list[dict],
                  unions: dict, refs: dict, reps: int) -> None:
    """Exporta las medidas, los frentes y el entorno experimental."""
    for name, data in [('replicates', raw), ('fronts', unions), ('normalization', refs)]:
        (out / f'{name}.json').write_text(json.dumps(data, indent=2), encoding='utf8')
    with (out / 'summary.csv').open('w', newline='', encoding='utf8') as file:
        writer = csv.DictWriter(file, fieldnames=summary[0].keys())
        writer.writeheader()
        writer.writerows(summary)
    environment = {'python': sys.version, 'platform': platform.platform(),
                   'cpu': platform.processor(), 'replicates': reps,
                   'bb_budget': DEFAULT_BUDGET, 'sa_steps_per_weight': STEPS}
    (out / 'environment.json').write_text(json.dumps(environment, indent=2), encoding='utf8')


def benchmark(paths: list[Path], out: Path, reps: int = 5) -> None:
    """Ejecuta el experimento completo, exporta resultados y genera gráficas."""
    out.mkdir(parents=True, exist_ok=True)
    raw, summary, unions, refs = [], [], {}, {}
    for path in paths:
        graph = Graph.load(path)
        n = graph.n
        data, grouped = run_replicates(path, n, reps)
        refs[n] = compute_metrics(graph, data)
        raw.extend(data)
        unions[n] = {}
        for method, rows in grouped.items():
            union = consolidate_front(rows)
            unions[n][method] = [asdict(solution) for solution in sorted(union, key=lambda solution: solution.values)]
            summary.append(summarize_method(n, method, rows, union, refs[n], reps))
    write_results(out, raw, summary, unions, refs, reps)
    from plots import plot
    plot(out, summary, unions, paths)


def main() -> None:
    """Procesa los argumentos de la línea de comandos."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('instances', nargs='*', type=Path)
    parser.add_argument('--benchmark', action='store_true')
    parser.add_argument('--algorithm', choices=METHODS, default='GEO')
    parser.add_argument('--seed', type=int, default=17000)
    parser.add_argument('--budget', type=int, default=DEFAULT_BUDGET,
                        help='Nodos máximos de BB (0 = sin límite, solo ejecución individual)')
    parser.add_argument('--out', type=Path, default=ROOT / 'results')
    args = parser.parse_args()
    if args.benchmark:
        benchmark(args.instances or sorted((ROOT / 'instances').glob('*.json')), args.out)
        return
    if len(args.instances) != 1:
        parser.error('Indique exactamente un archivo de instancia o --benchmark')
    if args.budget < 0:
        parser.error('El presupuesto debe ser no negativo')
    graph = Graph.load(args.instances[0])
    if args.algorithm == 'BB':
        front, info = bb(graph, args.seed, budget=args.budget or None)
    else:
        front, info = METHODS[args.algorithm](graph, args.seed)
    verify(graph, front)
    print(json.dumps({'algorithm': args.algorithm, 'info': info,
                      'front': [asdict(solution) for solution in front]}, indent=2))


if __name__ == '__main__':
    main()
