"""Run every approach on the same RouteProblem and measure the results."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..models import PRIORITY_RANK, Stop
from . import algorithms
from .metrics import priority_violations, route_total, timed
from .problem import RouteProblem


@dataclass(frozen=True)
class Approach:
    key: str
    name: str
    summary: str
    function: Callable[[RouteProblem], list[int]]
    honors_priorities: bool


APPROACHES = [
    Approach("entry", "Original entry order", "Stops in the order the driver typed them in.",
             algorithms.entry_order, False),
    Approach("nearest", "Nearest next stop", "Always drive to the closest unvisited stop. Ignores priorities.",
             algorithms.nearest_next_stop, False),
    Approach("priority", "RouteWise priority-aware", "Urgent, then High, then Normal; shortest order within each group.",
             algorithms.priority_aware, True),
    Approach("exact", "Exact shortest distance", "Shortest possible total distance (Held-Karp). Optimizes distance only and may ignore priorities.",
             algorithms.exact_shortest, False),
]

CURRENT = Approach("current", "Your current order", "Your active route exactly as it is now.",
                   algorithms.current_order, False)


@dataclass
class ApproachResult:
    approach: Approach
    order: list[int]
    distance_m: float
    duration_s: float | None  # None when no real driving-time data is available
    violations: int
    calc_ms: float
    extra_vs_shortest_m: float = 0.0


def build_problem(
    stops: list[Stop],
    distance_m: list[list[float]],
    respect_fixed: bool,
    return_to_start: bool,
) -> RouteProblem:
    """Turn a list of stops plus a distance matrix into a RouteProblem.

    respect_fixed=True  -> locked and delivered stops keep their positions in every approach
    respect_fixed=False -> every stop may move (a "clean" algorithm comparison)
    """
    fixed = frozenset(i for i, s in enumerate(stops) if s.locked or s.delivered) if respect_fixed else frozenset()
    return RouteProblem(
        distance_m=distance_m,
        priority_ranks=[PRIORITY_RANK[s.priority] for s in stops],
        entry_numbers=[s.entry_number for s in stops],
        fixed_positions=fixed,
        return_to_start=return_to_start,
    )


def run_comparison(
    problem: RouteProblem,
    duration_s: list[list[float]] | None = None,
    delivered: set[int] = frozenset(),
    include_current: bool = False,
) -> list[ApproachResult]:
    """Run each approach on the same problem. Nothing outside this function is changed."""
    approaches = ([CURRENT] if include_current else []) + APPROACHES
    results = []
    for approach in approaches:
        order, calc_ms = timed(approach.function, problem)
        results.append(
            ApproachResult(
                approach=approach,
                order=order,
                distance_m=route_total(order, problem.distance_m, problem.return_to_start),
                duration_s=route_total(order, duration_s, problem.return_to_start) if duration_s else None,
                violations=priority_violations(order, problem.priority_ranks, skip=set(delivered)),
                calc_ms=calc_ms,
            )
        )
    shortest = min(r.distance_m for r in results)
    for r in results:
        r.extra_vs_shortest_m = r.distance_m - shortest
    return results
