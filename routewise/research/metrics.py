"""Measurements reported for each approach."""
from __future__ import annotations

import time
from typing import Callable

from ..optimizer import route_cost


def route_total(order: list[int], matrix: list[list[float]], return_to_start: bool) -> float:
    """Total distance (or time, if given a duration matrix) for visiting stops in `order`."""
    return route_cost(order, matrix, return_to_start)


def priority_violations(order: list[int], priority_ranks: list[int], skip: set[int] = frozenset()) -> int:
    """How many pairs of stops are in the wrong priority order.

    A violation is a pair where a lower-priority stop is visited before a
    higher-priority one (e.g. Normal before Urgent). Each such pair counts once.
    Stops in `skip` (already delivered) are left out.
    """
    sequence = [stop for stop in order if stop not in skip]
    violations = 0
    for i, earlier in enumerate(sequence):
        for later in sequence[i + 1 :]:
            if priority_ranks[later] < priority_ranks[earlier]:
                violations += 1
    return violations


def timed(function: Callable, argument, repeats: int = 3):
    """Run function(argument) a few times; return (result, fastest time in milliseconds).

    Taking the fastest run reduces noise from whatever else the computer is doing.
    """
    best_ms, result = float("inf"), None
    for _ in range(repeats):
        started = time.perf_counter()
        result = function(argument)
        best_ms = min(best_ms, (time.perf_counter() - started) * 1000)
    return result, best_ms
