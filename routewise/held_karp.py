"""Exact route search (the Held-Karp algorithm), shared by the optimizer and the Research Lab.

Idea (dynamic programming): for every set of visited stops S and every stop
`last` in S, remember the cheapest way to leave the start, visit exactly the
stops in S, and end at `last`. Bigger sets are built from smaller ones, so the
same partial route is never checked twice. Work grows like n^2 * 2^n: about
100,000 steps for 10 stops, versus 3.6 million complete orders for brute force.

Rules about which stop may go where are passed in as `allowed(stop, position)`.
After visiting k stops the next stop goes in position k, so rules such as
"locked stop 3 stays in position 3" or "position 0 must be an Urgent stop"
fit in naturally.

Connections with no road (cost = inf, see reachability.py) are never used. If
no complete route follows the rules without one, the result is None: that is a
proof that no drivable order exists under those rules.
"""
from __future__ import annotations

import math
from typing import Callable


def held_karp(
    cost: list[list[float]],
    n: int,
    allowed: Callable[[int, int], bool] = lambda stop, position: True,
    return_to_start: bool = False,
) -> tuple[list[int], float] | None:
    """Cheapest order of stops 0..n-1 that obeys `allowed`, as (order, total cost), or None.

    Point 0 in `cost` is the start; stop i is point i + 1.
    """
    if n == 0:
        return [], 0.0

    # best[(visited_set, last)] = (cost so far, previous stop). Sets are bitmasks.
    best: dict[tuple[int, int], tuple[float, int | None]] = {}
    for stop in range(n):
        leg = cost[0][stop + 1]
        if allowed(stop, 0) and math.isfinite(leg):
            best[(1 << stop, stop)] = (leg, None)

    layer = list(best)  # states with 1 stop visited
    for position in range(1, n):
        next_layer: dict[tuple[int, int], tuple[float, int]] = {}
        for visited, last in layer:
            so_far = best[(visited, last)][0]
            for stop in range(n):
                if visited & (1 << stop) or not allowed(stop, position):
                    continue
                leg = cost[last + 1][stop + 1]
                if not math.isfinite(leg):
                    continue  # no road: never use this connection
                key = (visited | (1 << stop), stop)
                candidate = so_far + leg
                if key not in next_layer or candidate < next_layer[key][0] - 1e-9:
                    next_layer[key] = (candidate, last)
        best.update(next_layer)
        layer = list(next_layer)

    def finish_cost(state) -> float:
        total = best[state][0]
        return total + cost[state[1] + 1][0] if return_to_start else total

    finished = [state for state in layer if math.isfinite(finish_cost(state))]
    if not finished:
        return None
    state = min(finished, key=lambda s: (finish_cost(s), s[1]))
    total = finish_cost(state)

    order = []
    visited, last = state
    while last is not None:
        order.append(last)
        previous = best[(visited, last)][1]
        visited &= ~(1 << last)
        last = previous
    return order[::-1], total
