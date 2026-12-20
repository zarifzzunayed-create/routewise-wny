"""Route optimizer: picks an efficient order for the delivery stops.

How it works, in plain English:

1. "Fixed" stops (locked by the driver, or already delivered) stay exactly
   where they are in the list.
2. The other "free" stops are grouped by priority. Urgent stops take the
   earliest free positions, then High, then Normal.
3. Inside those rules we look for the order with the lowest total travel cost,
   using one of these methods (the result says which one was used):
     - "exhaustive": when there are at most EXACT_SEARCH_LIMIT allowed orders,
       try every one. The answer is the lowest-cost order under the rules.
     - "heuristic": for more orders, start with "always go to the nearest stop
       next", then keep swapping pairs / reversing stretches while that lowers
       the cost (2-opt style). Fast and usually good, but NOT guaranteed to be
       the lowest-cost order.
     - "exact_fallback": if the heuristic ends up using a connection with no road
       (see reachability.py), run an exact search (Held-Karp) instead. It finds
       the lowest-cost drivable order under the rules, or proves none exists.

Connections with no road have cost inf, so they can never be part of a route
that looks valid. If every order allowed by the rules needs one, the result has
drivable=False and returns the current order unchanged (even if that current
order happens to be drivable, it doesn't follow the rules).

The optimizer only needs a cost matrix, so it works the same whether costs are
straight-line meters or real driving seconds from a routing service.

Index convention: point 0 in the cost matrix is the starting location and
stop number i (0-based, in the current list order) is point i + 1.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import permutations, product
from math import factorial, inf

from .held_karp import held_karp

# Try every order when there are at most this many allowed orders (8! = 40,320).
EXACT_SEARCH_LIMIT = 40_320

METHOD_DESCRIPTIONS = {
    "unchanged": "Nothing to reorder: at most one stop is free to move.",
    "exhaustive": "Exhaustive search: every order allowed by your priorities and locks was checked, "
                  "so this is the lowest-cost order under those rules.",
    "heuristic": "Heuristic search (nearest stop first, then swaps and reversals): usually close to the best, "
                 "but not guaranteed to be the lowest-cost order.",
    "exact_fallback": "The quick heuristic ran into a connection with no road route, so an exact search "
                      "(Held-Karp) was used: this is the lowest-cost drivable order under your priorities and locks.",
}


@dataclass
class OptimizationResult:
    order: list[int]  # new stop order; the CURRENT order when drivable is False
    cost: float  # total cost of `order` (inf if it uses a connection with no road)
    method: str  # one of METHOD_DESCRIPTIONS
    drivable: bool  # True only if `order` follows the priority/lock rules AND every leg has a road
    orders_checked: int | None = None  # how many orders the exhaustive search compared

    @property
    def guaranteed_best(self) -> bool:
        """True when the method proves this is the lowest-cost order under the rules."""
        return self.method != "heuristic"

    @property
    def description(self) -> str:
        return METHOD_DESCRIPTIONS[self.method]


def route_cost(order: list[int], cost: list[list[float]], return_to_start: bool = False) -> float:
    """Total cost of leaving the start and visiting the stops in `order` (inf if any leg has no road)."""
    total = 0.0
    previous = 0  # the start
    for stop in order:
        total += cost[previous][stop + 1]
        previous = stop + 1
    if return_to_start and order:
        total += cost[previous][0]
    return total


def optimize_route(
    cost: list[list[float]],
    priority_ranks: list[int],
    fixed_positions: set[int] | list[int] = (),
    return_to_start: bool = False,
) -> OptimizationResult:
    """Find a good stop order and report how it was found.

    cost             -- (n + 1) x (n + 1) matrix; point 0 is the start; inf = no road
    priority_ranks   -- one number per stop; lower is more urgent (0 = Urgent)
    fixed_positions  -- list positions whose stop must not move
    return_to_start  -- include the drive back to the start in the cost
    """
    n = len(priority_ranks)
    fixed = set(fixed_positions)
    current = list(range(n))
    free_positions = [p for p in range(n) if p not in fixed]
    if len(free_positions) <= 1:
        current_cost = route_cost(current, cost, return_to_start)
        return OptimizationResult(current, current_cost, "unchanged", math.isfinite(current_cost))

    # Group free stops by priority, most urgent group first.
    ranks_present = sorted({priority_ranks[p] for p in free_positions})
    groups = [[p for p in free_positions if priority_ranks[p] == r] for r in ranks_present]

    def assemble(groups_in_order) -> list[int]:
        """Put fixed stops in place and fill free positions group by group."""
        order = list(current)
        free_stops_in_order = [stop for group in groups_in_order for stop in group]
        for position, stop in zip(free_positions, free_stops_in_order):
            order[position] = stop
        return order

    def total(groups_in_order) -> float:
        return route_cost(assemble(groups_in_order), cost, return_to_start)

    combinations = 1
    for group in groups:
        combinations *= factorial(len(group))

    if combinations <= EXACT_SEARCH_LIMIT:
        best_groups, best_cost = None, inf
        for choice in product(*(permutations(group) for group in groups)):
            choice_cost = total(choice)
            if choice_cost < best_cost - 1e-9:
                best_groups, best_cost = choice, choice_cost
        if best_groups is None:  # every allowed order needs a connection with no road
            return OptimizationResult(current, route_cost(current, cost, return_to_start), "exhaustive", False, combinations)
        return OptimizationResult(assemble(best_groups), best_cost, "exhaustive", True, combinations)

    groups = _improve(_nearest_neighbour(n, fixed, groups, cost), total)
    heuristic_cost = total(groups)
    if math.isfinite(heuristic_cost):
        return OptimizationResult(assemble(groups), heuristic_cost, "heuristic", True)

    # The heuristic got stuck on a missing road. An exact search either finds a
    # drivable order that follows the same rules, or proves there isn't one.
    rank_for_slot = {}
    for position, rank in zip(free_positions, [priority_ranks[s] for g in groups for s in g]):
        rank_for_slot[position] = rank

    def allowed(stop: int, position: int) -> bool:
        if position in fixed:
            return stop == position
        return stop not in fixed and priority_ranks[stop] == rank_for_slot[position]

    found = held_karp(cost, n, allowed, return_to_start)
    if found is None:
        return OptimizationResult(current, route_cost(current, cost, return_to_start), "exact_fallback", False)
    return OptimizationResult(found[0], found[1], "exact_fallback", True)


def optimize_order(
    cost: list[list[float]],
    priority_ranks: list[int],
    fixed_positions: set[int] | list[int] = (),
    return_to_start: bool = False,
) -> list[int]:
    """Just the new order (see optimize_route for the details of how it was found)."""
    return optimize_route(cost, priority_ranks, fixed_positions, return_to_start).order


def has_drivable_order(cost: list[list[float]], n: int, fixed_positions=(), return_to_start: bool = False) -> bool:
    """Is there ANY drivable order, ignoring priorities (fixed positions still respected)?"""
    fixed = set(fixed_positions)

    def allowed(stop: int, position: int) -> bool:
        return stop == position if position in fixed else stop not in fixed

    return held_karp(cost, n, allowed, return_to_start) is not None


def _nearest_neighbour(n, fixed, groups, cost):
    """First guess: from each position, go to the nearest unvisited stop of the right priority.

    Connections with no road (inf) are only picked if nothing else is left.
    """
    remaining = [list(group) for group in groups]
    result = [[] for _ in groups]
    # Which priority group each free position belongs to, in list order.
    group_for_slot = iter([i for i, group in enumerate(groups) for _ in group])
    previous_point = 0  # start
    for position in range(n):
        if position in fixed:
            previous_point = position + 1
            continue
        g = next(group_for_slot)
        nearest = min(remaining[g], key=lambda stop: (cost[previous_point][stop + 1], stop))
        remaining[g].remove(nearest)
        result[g].append(nearest)
        previous_point = nearest + 1
    return result


def _improve(groups, total, max_rounds: int = 50):
    """Keep swapping two stops or reversing a stretch while it lowers the cost."""
    groups = [list(group) for group in groups]
    best = total(groups)
    for _ in range(max_rounds):
        improved = False
        for group in groups:
            for i in range(len(group) - 1):
                for j in range(i + 1, len(group)):
                    # Move 1: swap two stops.
                    group[i], group[j] = group[j], group[i]
                    candidate = total(groups)
                    if candidate < best - 1e-9:
                        best, improved = candidate, True
                    else:
                        group[i], group[j] = group[j], group[i]  # undo
                    # Move 2: reverse the stretch between them (2-opt).
                    group[i : j + 1] = group[i : j + 1][::-1]
                    candidate = total(groups)
                    if candidate < best - 1e-9:
                        best, improved = candidate, True
                    else:
                        group[i : j + 1] = group[i : j + 1][::-1]  # undo
        if not improved:
            break
    return groups
