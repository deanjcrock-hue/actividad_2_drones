"""Métricas exactas para conjuntos finitos en tres objetivos."""
from itertools import combinations
from math import dist
from typing import Sequence


def normalize(values: Sequence[float], low: Sequence[float],
              high: Sequence[float]) -> tuple[float, ...]:
    """Normaliza cada objetivo entre cero y uno según sus extremos."""
    # Si todos los valores son iguales, pongo cero para no dividir entre cero.
    return tuple((value - minimum) / (maximum - minimum) if maximum > minimum else 0.
                 for value, minimum, maximum in zip(values, low, high))


def area2(points: Sequence[Sequence[float]], ref: Sequence[float]) -> float:
    """Calcula el área dominada en dos dimensiones."""
    ys = sorted(set(point[0] for point in points) | {ref[0]})
    area = 0.
    for left, right in zip(ys, ys[1:]):
        z = min((point[1] for point in points if point[0] <= left), default=ref[1])
        area += (right - left) * (ref[1] - z)
    return area


def hypervolume(points: Sequence[Sequence[float]],
                ref: Sequence[float] = (1.1, 1.1, 1.1)) -> float:
    """Calcula el volumen dominado en tres dimensiones respecto a la referencia."""
    if not points:
        return 0.
    xs = sorted(set(point[0] for point in points) | {ref[0]})
    volume = 0.
    # Divido el volumen en franjas y voy sumando el area por su anchura.
    for left, right in zip(xs, xs[1:]):
        volume += (right - left) * area2(
            [(point[1], point[2]) for point in points if point[0] <= left], ref[1:])
    return volume


def diversity(points: Sequence[Sequence[float]]) -> float:
    """Calcula la distancia euclídea media entre parejas de puntos."""
    pairs = list(combinations(points, 2))
    return sum(dist(first, second) for first, second in pairs) / len(pairs) if pairs else 0.
