"""The route-ordering approaches compared in the Research Lab.

Every function takes a RouteProblem and returns an AlgorithmOutput: the order
(a list of stop indices, e.g. [2, 0, 1] = "stop 2, then stop 0, then stop 1")
plus a short note on how it was found.

All of them treat `problem.fixed_positions` the same way: a stop at a fixed
position (locked or already delivered) stays exactly where it is, and the
algorithm only decides the order of the other ("free") stops.

Connections with no road have cost inf (see reachability.py). Whether an
order uses one is measured afterwards in compare.py, for every approach alike.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..held_karp import held_karp
from ..optimizer import optimize_route
from .problem import RouteProblem


@dataclass
class AlgorithmOutput:
    order: list[int]
    method: str  # how the order was found, shown in the results table
    guaranteed_best: bool = False  # proven lowest-cost for what this approach optimizes
    failed: bool = False  # the approach found no order that meets its own rules without a missing road


def current_order(problem: RouteProblem) -> AlgorithmOutput:
    """The route exactly as it is now (a reference point, not an algorithm)."""
    return AlgorithmOutput(list(range(problem.n)), "Reference (no search)")


def entry_order(problem: RouteProblem) -> AlgorithmOutput:
    """Stops in the order the driver typed them in."""
    order = list(range(problem.n))
    free_by_entry = sorted(problem.free_positions, key=lambda stop: problem.entry_numbers[stop])
    for position, stop in zip(problem.free_positions, free_by_entry):
        order[position] = stop
    return AlgorithmOutput(order, "Reference (no search)")


def nearest_next_stop(problem: RouteProblem) -> AlgorithmOutput:
    """Greedy: from wherever you are, drive to the closest stop you haven't visited.

    Fast and simple, but it can paint itself into a corner and leave a far-away
    stop for last. It ignores priorities. A connection with no road is only
    taken when no reachable stop is left, which then shows up as "not drivable".
    """
    cost = problem.distance_m
    remaining = set(problem.free_positions)
    order = list(range(problem.n))
    here = 0  # the start
    for position in range(problem.n):
        if position not in problem.fixed_positions:
            nearest = min(remaining, key=lambda stop: (cost[here][stop + 1], stop))
            remaining.remove(nearest)
            order[position] = nearest
        here = order[position] + 1
    return AlgorithmOutput(order, "Greedy (no guarantee)")


def priority_aware(problem: RouteProblem) -> AlgorithmOutput:
    """RouteWise's own optimizer: Urgent, then High, then Normal; lowest cost within those rules."""
    result = optimize_route(problem.distance_m, problem.priority_ranks, problem.fixed_positions, problem.return_to_start)
    method = {
        "unchanged": "Nothing to reorder",
        "exhaustive": f"Exhaustive: all {result.orders_checked:,} allowed orders checked" if result.orders_checked else "Exhaustive",
        "heuristic": "Heuristic: nearest stop + swaps (not guaranteed shortest)",
        "exact_fallback": "Exact search (Held-Karp), after the heuristic hit a missing road",
    }[result.method]
    if not result.drivable:
        method = "No drivable order follows the priority and lock rules"
    return AlgorithmOutput(result.order, method, result.guaranteed_best, failed=not result.drivable)


def exact_shortest(problem: RouteProblem) -> AlgorithmOutput:
    """The shortest possible drivable order, found with the Held-Karp algorithm (see held_karp.py).

    Ignores priorities: it ONLY minimizes distance. Fixed positions are kept.
    If no drivable order exists, the current order is returned and will be
    reported as not drivable.
    """
    fixed = problem.fixed_positions  # in the current order, stop i sits at position i

    def allowed(stop: int, position: int) -> bool:
        return stop == position if position in fixed else stop not in fixed

    found = held_karp(problem.distance_m, problem.n, allowed, problem.return_to_start)
    if found is None:
        return AlgorithmOutput(list(range(problem.n)), "Exact (Held-Karp): no drivable order exists", True, failed=True)
    return AlgorithmOutput(found[0], "Exact (Held-Karp): guaranteed shortest", True)
