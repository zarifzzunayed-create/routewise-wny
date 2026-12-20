"""Unreachable connections: how they are represented and explained.

A routing service can report that there is NO drivable road between two
points (an island, a closed road network, a point on a private road, ...).
OpenRouteService marks those pairs as null in its matrix.

RouteWise stores such a pair as UNREACHABLE (math.inf). Because inf + anything
is still inf, a route that uses an unreachable connection can never add up to a
believable number. Check with `is_reachable()` before showing any distance or time.
"""
from __future__ import annotations

import math

UNREACHABLE = math.inf


def is_reachable(value: float | None) -> bool:
    return value is not None and math.isfinite(value)


def unreachable_legs(order: list[int], matrix: list[list[float]], return_to_start: bool = False) -> list[tuple[int, int]]:
    """Legs of a route that have no road connection, as (from_point, to_point).

    Point 0 is the start and stop i is point i + 1 (same convention as optimizer.py).
    """
    points = [0] + [stop + 1 for stop in order] + ([0] if return_to_start and order else [])
    return [(a, b) for a, b in zip(points, points[1:]) if not is_reachable(matrix[a][b])]


def describe_unreachable(matrix: list[list[float]], point_names: list[str], limit: int = 3) -> str | None:
    """Plain-English summary of which points have missing road connections, or None if all are connected.

    Lists the points with the most missing connections first, since those are
    usually the address worth checking.
    """
    n = len(matrix)
    cut_off_from: list[set[int]] = [set() for _ in range(n)]  # other points it can't drive to or from
    for a in range(n):
        for b in range(n):
            if a != b and not is_reachable(matrix[a][b]):
                cut_off_from[a].add(b)
                cut_off_from[b].add(a)
    worst = sorted(((len(others), -point) for point, others in enumerate(cut_off_from) if others), reverse=True)[:limit]
    if not worst:
        return None
    parts = []
    for count, negative_point in worst:
        parts.append(f"{point_names[-negative_point]} (no road to or from {count} other point{'s' if count != 1 else ''})")
    return "No drivable road connection was found for: " + "; ".join(parts) + "."
