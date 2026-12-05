"""Modelo compartido: visibilidad, batería y archivo de Pareto (minimización)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from math import ceil, hypot
from pathlib import Path
from typing import Any, Sequence

EPS = 1e-9
Point = Sequence[float]
Polygon = Sequence[Point]
Values = tuple[int, int, int]
BatteryState = tuple[int, int, int, int]
Weights = tuple[float, float, float]


def orientation(start: Point, end: Point, point: Point) -> int:
    """Devuelve el signo del giro entre tres puntos."""
    # Calculo el determinante para saber hacia qué lado gira el segmento.
    determinant = ((end[0] - start[0]) * (point[1] - start[1])
                   - (end[1] - start[1]) * (point[0] - start[0]))
    return (determinant > EPS) - (determinant < -EPS)


def on_segment(start: Point, end: Point, point: Point) -> bool:
    """Comprueba si un punto pertenece a un segmento, incluidos sus extremos."""
    return orientation(start, end, point) == 0 and all(
        min(start[k], end[k]) - EPS <= point[k] <= max(start[k], end[k]) + EPS
        for k in (0, 1)
    )


def intersects(start: Point, end: Point, other_start: Point,
               other_end: Point) -> bool:
    """Comprueba si dos segmentos se cruzan o se tocan."""
    first = orientation(start, end, other_start)
    second = orientation(start, end, other_end)
    third = orientation(other_start, other_end, start)
    fourth = orientation(other_start, other_end, end)
    # Compruebo tambien los extremos por si los segmentos se solapan.
    return (first * second < 0 and third * fourth < 0) or any((
        on_segment(start, end, other_start),
        on_segment(start, end, other_end),
        on_segment(other_start, other_end, start),
        on_segment(other_start, other_end, end),
    ))


def inside(point: Point, polygon: Polygon) -> bool:
    """Indica si el punto está dentro del polígono o en su borde."""
    hit = False
    for start, end in zip(polygon, polygon[1:] + polygon[:1]):
        if on_segment(start, end, point):
            return True
        if (start[1] > point[1]) != (end[1] > point[1]):
            x = start[0] + (point[1] - start[1]) * (end[0] - start[0]) / (end[1] - start[1])
            if x > point[0]:
                hit = not hit
    return hit


def visible(start: Point, end: Point, polygons: Sequence[Polygon]) -> bool:
    """Comprueba que el trayecto no toque ni atraviese zonas prohibidas."""
    for polygon in polygons:
        if inside(start, polygon) or inside(end, polygon):
            return False
        for edge_start, edge_end in zip(polygon, polygon[1:] + polygon[:1]):
            if intersects(start, end, edge_start, edge_end):
                return False
    return True


def point_segment(point: Point, start: Point, end: Point) -> float:
    """Calcula la distancia mínima de un punto a un segmento."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    projection = ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / (dx * dx + dy * dy)
    t = max(0, min(1, projection))
    return hypot(point[0] - start[0] - t * dx, point[1] - start[1] - t * dy)


@dataclass(frozen=True)
class Solution:
    """Representa una ruta factible con sus objetivos y recargas."""
    route: tuple[int, ...]
    values: Values
    charges: tuple[int, ...]
    energy: int


class Graph:
    """Construye el grafo dirigido a partir de una instancia."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data
        self.points = [tuple(vertex['xy']) for vertex in data['vertices']]
        self.n = len(self.points) - 1
        self.stations = {i for i, vertex in enumerate(data['vertices'])
                         if vertex['station'] and i != 0}
        self.capacity = data['capacity']
        self._validate()
        self.edges = self._build_edges()
        self.scale = self._calculate_scale()

    def _validate(self) -> None:
        """Valida los destinos, la capacidad y las zonas prohibidas."""
        if self.n < 2 or self.capacity <= 0 or len(set(self.points)) != len(self.points):
            raise ValueError('Instancia no válida')
        if any(inside(point, zone) for point in self.points for zone in self.data['no_fly']):
            raise ValueError('Vértice dentro de zona no-fly')

    def _edge_weight(self, start: Point, end: Point) -> Values:
        """Calcula la distancia, el riesgo sintético y la energía de una arista."""
        distance = hypot(start[0] - end[0], start[1] - end[1])
        # Cojo la distancia a cada zona sensible para calcular el riesgo, no una probabilidad.
        exposure = sum(zone['weight'] / (1 + (point_segment(zone['xy'], start, end) / zone['radius']) ** 2)
                       for zone in self.data['sensitive'])
        east = (end[0] - start[0]) / distance
        return (
            round(1000 * distance),
            round(1000 * distance * (0.1 + exposure) * (1 + 0.12 * east)),
            ceil(100 * distance * (1 + 0.20 * east)),
        )

    def _build_edges(self) -> list[list[Values | None]]:
        """Construye la matriz de aristas visibles y alcanzables."""
        edges = [[None] * (self.n + 1) for _ in self.points]
        for origin, start in enumerate(self.points):
            for destination, end in enumerate(self.points):
                if origin == destination or not visible(start, end, self.data['no_fly']):
                    continue
                weight = self._edge_weight(start, end)
                if weight[2] <= self.capacity:
                    edges[origin][destination] = weight
        return edges

    def _calculate_scale(self) -> Values:
        """Calcula las escalas utilizadas en los costes ponderados."""
        return tuple(max(1, (self.n + 1) * max(
            (weight[k] for row in self.edges for weight in row if weight), default=1
        )) for k in range(3))

    @classmethod
    def load(cls, path: str | Path) -> Graph:
        """Carga una instancia desde un fichero JSON."""
        with open(path, encoding='utf8') as file:
            return cls(json.load(file))

    def advance(self, state: BatteryState, destination: int,
                energy: int) -> BatteryState | None:
        """Carga completa lo más tarde posible, antes de superar capacidad.

        Estado: consumo acumulado, consumo al cargar, última estación visitada
        y número de recargas. La estación candidata siempre es alcanzable.
        """
        total, last, station, count = state
        total += energy
        # Si me quedo sin bateria, uso la última estación alcanzable.
        if total - last > self.capacity:
            if station <= last or total - station > self.capacity:
                return None
            last = station
            count += 1
        if destination in self.stations:
            station = total
        return total, last, station, count

    def evaluate(self, route: Sequence[int]) -> Solution | None:
        """Evalúa una ruta completa y devuelve None si no es factible."""
        if len(route) != self.n or set(route) != set(range(1, self.n + 1)):
            return None
        state = (0, 0, 0, 0)
        distance = risk = 0
        charges = []
        candidate = None
        # Añado el depósito al principio y al final para cerrar el circuito.
        for origin, destination in zip((0,) + tuple(route), tuple(route) + (0,)):
            weight = self.edges[origin][destination]
            if weight is None:
                return None
            next_state = self.advance(state, destination, weight[2])
            if next_state is None:
                return None
            if next_state[3] > state[3]:
                charges.append(candidate)
            if destination in self.stations:
                candidate = destination
            state = next_state
            distance += weight[0]
            risk += weight[1]
        return Solution(tuple(route), (distance, risk, state[3]), tuple(charges), state[0])


def dominates(first: Values, second: Values) -> bool:
    """Comprueba la dominancia estricta de Pareto para minimización."""
    return (first != second and first[0] <= second[0]
            and first[1] <= second[1] and first[2] <= second[2])


def insert(front: list[Solution], solution: Solution | None) -> None:
    """Inserta una solución no dominada y elimina las que domina."""
    if solution is None or any(other.values == solution.values or dominates(other.values, solution.values) for other in front):
        return
    front[:] = [other for other in front if not dominates(solution.values, other.values)]
    front.append(solution)


def score(graph: Graph, solution: Solution, weights: Weights) -> float:
    """Calcula el coste ponderado y escalado de una solución."""
    return sum(value * weight / scale for value, weight, scale in
               zip(solution.values, weights, (graph.scale[0], graph.scale[1], graph.n)))
