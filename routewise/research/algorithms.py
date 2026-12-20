"""The route-ordering approaches compared in the Research Lab.

Every function takes a RouteProblem and returns an order: a list of stop
indices, e.g. [2, 0, 1] means "visit stop 2, then stop 0, then stop 1".

All of them treat `problem.fixed_positions` the same way: a stop at a fixed
position (locked or already delivered) stays exactly where it is, and the
algorithm only decides the order of the other ("free") stops.
"""
from __future__ import annotations

from ..optimizer import optimize_order
from .problem import RouteProblem


def current_order(problem: RouteProblem) -> list[int]:
    """The route exactly as it is now (a reference point, not an algorithm)."""
    return list(range(problem.n))


def entry_order(problem: RouteProblem) -> list[int]:
    """Stops in the order the driver typed them in."""
    order = list(range(problem.n))
    free_by_entry = sorted(problem.free_positions, key=lambda stop: problem.entry_numbers[stop])
    for position, stop in zip(problem.free_positions, free_by_entry):
        order[position] = stop
    return order


def nearest_next_stop(problem: RouteProblem) -> list[int]:
    """Greedy: from wherever you are, drive to the closest stop you haven't visited.

    Fast and simple, but it can paint itself into a corner and leave a far-away
    stop for last. It ignores priorities.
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
    return order


def priority_aware(problem: RouteProblem) -> list[int]:
    """RouteWise's own optimizer: Urgent, then High, then Normal; shortest within each group."""
    return optimize_order(
        problem.distance_m,
        problem.priority_ranks,
        problem.fixed_positions,
        problem.return_to_start,
    )


def exact_shortest(problem: RouteProblem) -> list[int]:
    """The shortest possible order, found with the Held-Karp algorithm.

    Ignores priorities: it ONLY minimizes distance.

    Idea (dynamic programming): for every set of visited stops S and every stop
    `last` in S, remember the cheapest way to start at the start, visit exactly
    the stops in S, and end at `last`. Bigger sets are built from smaller ones,
    so we never re-check the same partial route twice. Work grows like
    n^2 * 2^n: about 100,000 steps for 10 stops, versus 3.6 million full orders
    for brute force.

    Fixed positions fit in naturally: after visiting k stops, the next stop
    goes in position k, so position k only accepts its fixed stop (if any),
    and fixed stops are never used anywhere else.
    """
    n, cost = problem.n, problem.distance_m
    if n == 0:
        return []
    fixed = problem.fixed_positions  # in the current order, stop i sits at position i

    def allowed(stop: int, position: int) -> bool:
        if position in fixed:
            return stop == position
        return stop not in fixed

    # best[(visited_set, last)] = (cost so far, previous stop). Sets are bitmasks.
    best: dict[tuple[int, int], tuple[float, int | None]] = {}
    for stop in range(n):
        if allowed(stop, 0):
            best[(1 << stop, stop)] = (cost[0][stop + 1], None)

    layer = list(best)  # states with 1 stop visited
    for position in range(1, n):
        next_layer = {}
        for visited, last in layer:
            so_far = best[(visited, last)][0]
            for stop in range(n):
                if visited & (1 << stop) or not allowed(stop, position):
                    continue
                key = (visited | (1 << stop), stop)
                candidate = so_far + cost[last + 1][stop + 1]
                if key not in next_layer or candidate < next_layer[key][0] - 1e-9:
                    next_layer[key] = (candidate, last)
        best.update(next_layer)
        layer = list(next_layer)

    # Pick the best final stop (adding the drive home if needed), then walk back.
    def finish_cost(state):
        total = best[state][0]
        return total + cost[state[1] + 1][0] if problem.return_to_start else total

    state = min(layer, key=lambda s: (finish_cost(s), s[1]))
    order = []
    visited, last = state
    while last is not None:
        order.append(last)
        previous = best[(visited, last)][1]
        visited &= ~(1 << last)
        last = previous
    return order[::-1]
