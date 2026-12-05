"""Casos límite y comprobaciones de las funciones extraídas."""
import json
from dataclasses import asdict
import unittest
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from common import Graph, inside, intersects, on_segment, orientation, point_segment
from exact_bb.solver import lower_bound, minimum_outgoing, solve
from geo_heuristic.solver import greedy_route, WEIGHTS
from metaheuristic.solver import neighbor
from metrics import normalize, hypervolume, diversity
from run import compute_metrics, run_replicates, consolidate_front, summarize_method, write_results

ROOT = Path(__file__).resolve().parents[1]


class GeometryTests(unittest.TestCase):
    def test_orientation(self):
        self.assertEqual(orientation((0, 0), (1, 0), (0, 1)), 1)
        self.assertEqual(orientation((0, 0), (1, 0), (0, -1)), -1)
        self.assertEqual(orientation((0, 0), (1, 0), (2, 0)), 0)

    def test_segment_endpoint(self):
        self.assertTrue(on_segment((0, 0), (2, 0), (2, 0)))
        self.assertFalse(on_segment((0, 0), (2, 0), (3, 0)))

    def test_parallel_segments(self):
        self.assertFalse(intersects((0, 0), (2, 0), (0, 1), (2, 1)))

    def test_polygon_boundary(self):
        self.assertTrue(inside((1, 0), [(0, 0), (2, 0), (2, 2), (0, 2)]))

    def test_point_segment_distance(self):
        self.assertEqual(point_segment((1, 3), (0, 0), (2, 0)), 3)
        self.assertEqual(point_segment((3, 0), (0, 0), (2, 0)), 1)


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / 'instances/n10.json').read_text(encoding='utf8'))

    def test_invalid_capacity(self):
        self.data['capacity'] = 0
        with self.assertRaises(ValueError):
            Graph(self.data)

    def test_duplicate_vertex(self):
        self.data['vertices'][1]['xy'] = self.data['vertices'][0]['xy']
        with self.assertRaises(ValueError):
            Graph(self.data)

    def test_vertex_in_no_fly_zone(self):
        self.data['vertices'][1]['xy'] = [-3, 0]
        with self.assertRaises(ValueError):
            Graph(self.data)

    def test_edges_and_scale(self):
        graph = Graph(self.data)
        self.assertTrue(all(graph.edges[i][i] is None for i in range(graph.n + 1)))
        self.assertTrue(all(weight[2] <= graph.capacity for row in graph.edges for weight in row if weight))
        self.assertTrue(all(scale > 0 for scale in graph.scale))

    def test_battery_exact_capacity(self):
        graph = Graph(self.data)
        self.assertEqual(graph.advance((0, 0, 0, 0), 0, graph.capacity),
                         (graph.capacity, 0, 0, 0))
        self.assertIsNone(graph.advance((0, 0, 0, 0), 0, graph.capacity + 1))


class AlgorithmTests(unittest.TestCase):
    def test_lower_bound(self):
        graph = Graph.load(ROOT / 'instances/n10.json')
        min_out = minimum_outgoing(graph)
        remaining = tuple(sum(row[k] for row in min_out[1:]) for k in range(3))
        bound = lower_bound(graph, min_out, 0, 0, 0, (0, 0, 0, 0), remaining)
        for solution in solve(graph)[0]:
            self.assertTrue(all(a <= b for a, b in zip(bound, solution.values)))

    def test_neighbor_preserves_permutation(self):
        route = tuple(range(1, 11))
        rng = Random(31)
        for _ in range(100):
            candidate = neighbor(route, rng)
            self.assertEqual(sorted(candidate), list(route))
        self.assertEqual(route, tuple(range(1, 11)))

    def test_neighbor_reproducibility(self):
        route = (1, 2, 3, 4)
        self.assertEqual(neighbor(route, Random(5)), neighbor(route, Random(5)))

    def test_greedy_route(self):
        graph = Graph.load(ROOT / 'instances/n10.json')
        routes = [greedy_route(graph, first, weights) for weights in WEIGHTS
                  for first in range(1, graph.n + 1)]
        self.assertTrue(any(route is not None and graph.evaluate(route) is not None for route in routes))
        for route in routes:
            if route is not None:
                self.assertEqual(set(route), set(range(1, graph.n + 1)))


class MetricTests(unittest.TestCase):
    def test_normalization_constant_axis(self):
        self.assertEqual(normalize((2, 3, 5), (1, 3, 0), (3, 3, 10)), (.5, 0., .5))

    def test_empty_front(self):
        self.assertEqual(hypervolume([]), 0.)
        self.assertEqual(diversity([]), 0.)

    def test_duplicate_points(self):
        self.assertEqual(diversity([(0, 0, 0), (0, 0, 0)]), 0.)
        self.assertEqual(hypervolume([(0, 0, 0)] * 2, (1, 1, 1)), 1.)


class BenchmarkTests(unittest.TestCase):
    def test_replicate_metrics_and_export(self):
        path = ROOT / 'instances/n10.json'
        graph = Graph.load(path)
        data, grouped = run_replicates(path, graph.n, 1)
        self.assertEqual(len(data), 3)
        refs = compute_metrics(graph, data)
        summary = []
        unions = {graph.n: {}}
        for method, rows in grouped.items():
            union = consolidate_front(rows)
            self.assertEqual(len(union), len(rows[0]['front']))
            self.assertEqual(rows[0]['seed'], 17100)
            self.assertEqual(rows[0]['size'], len(union))
            summary.append(summarize_method(graph.n, method, rows, union, refs, 1))
            unions[graph.n][method] = [asdict(solution) for solution in union]
        with TemporaryDirectory() as directory:
            out = Path(directory)
            write_results(out, data, summary, unions, {graph.n: refs}, 1)
            self.assertEqual(len(json.loads((out / 'replicates.json').read_text())), 3)
            self.assertTrue((out / 'summary.csv').is_file())
            self.assertTrue((out / 'fronts.json').is_file())
            self.assertTrue((out / 'normalization.json').is_file())
            self.assertTrue((out / 'environment.json').is_file())


if __name__ == '__main__':
    unittest.main()
