"""Unreachable road connections, using simulated routing data (no API key, no network)."""
import math

import pytest

from routewise import routing
from routewise.formatting import format_duration, format_miles
from routewise.held_karp import held_karp
from routewise.optimizer import EXACT_SEARCH_LIMIT, has_drivable_order, optimize_route, route_cost
from routewise.reachability import UNREACHABLE, describe_unreachable, is_reachable, unreachable_legs
from routewise.research.compare import run_comparison
from routewise.research.problem import RouteProblem

INF = UNREACHABLE


def line_matrix(n):
    """Start at x=0, stop i at x=i+1; every pair connected."""
    return [[float(abs(a - b)) for b in range(n + 1)] for a in range(n + 1)]


def cut(matrix, a, b, both_ways=True):
    matrix[a][b] = INF
    if both_ways:
        matrix[b][a] = INF
    return matrix


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload, self.status_code, self.ok = payload, status, status < 400

    def json(self):
        return self._payload


# ---- routing: null in the matrix never becomes a number ---------------------- #
def test_ors_matrix_null_is_unreachable_in_both_matrices(monkeypatch):
    # distance known but duration null (and vice versa): the pair must be unreachable in both.
    payload = {
        "distances": [[0, 1200, 900], [1200, 0, None], [900, 800, 0]],
        "durations": [[0, 100, 80], [100, 0, 70], [80, None, 0]],
    }
    monkeypatch.setattr(routing.requests, "post", lambda *a, **k: FakeResponse(payload))
    distances, durations = routing.OpenRouteServiceRouter("k").distance_and_duration_matrix([(0, 0), (0, 1), (0, 2)])
    for a, b in [(1, 2), (2, 1)]:
        assert distances[a][b] == INF and durations[a][b] == INF
    assert distances[0][1] == 1200 and durations[0][1] == 100


def test_ors_matrix_wrong_shape_is_an_error(monkeypatch):
    monkeypatch.setattr(routing.requests, "post", lambda *a, **k: FakeResponse({"durations": [[0, 1]]}))
    with pytest.raises(routing.RoutingError):
        routing.OpenRouteServiceRouter("k").matrix([(0, 0), (0, 1)])


def test_ors_no_route_found_message(monkeypatch):
    payload = {"error": {"code": 2009, "message": "Route could not be found - Unable to find a route between points 1 and 2"}}
    monkeypatch.setattr(routing.requests, "post", lambda *a, **k: FakeResponse(payload, status=404))
    with pytest.raises(routing.RoutingError, match="no drivable road route"):
        routing.OpenRouteServiceRouter("k").route([(0, 0), (0, 1)])


def test_formatting_never_prints_infinite_values():
    assert format_miles(INF) == "no road route"
    assert format_duration(INF) == "no road route"
    assert format_miles(None) == "no road route"
    assert "inf" not in format_miles(INF).lower() and "1000000" not in format_duration(INF)


# ---- reachability helpers ----------------------------------------------------- #
def test_unreachable_legs_and_description():
    m = cut(line_matrix(3), 1, 2)
    assert unreachable_legs([0, 1, 2], m) == [(1, 2)]
    assert unreachable_legs([1, 0, 2], m) == [(2, 1)]
    assert unreachable_legs([0, 2, 1], m) == []
    assert not is_reachable(INF) and is_reachable(0.0)
    m = line_matrix(3)
    for other in range(4):
        if other != 2:
            cut(m, 2, other)  # stop 2 (point 2) is cut off from everything
    text = describe_unreachable(m, ["Start", "A", "B", "C"])
    assert text.startswith("No drivable road connection was found for: B (no road to or from 3 other points)")
    assert describe_unreachable(line_matrix(3), ["Start", "A", "B", "C"]) is None


# ---- optimizer avoids missing roads ------------------------------------------- #
def test_exhaustive_avoids_unreachable_leg():
    m = cut(line_matrix(4), 1, 2)  # the natural order 0,1,2,3 would use point1 -> point2
    result = optimize_route(m, [2, 2, 2, 2])
    assert result.method == "exhaustive" and result.guaranteed_best
    assert result.drivable and math.isfinite(result.cost)
    assert unreachable_legs(result.order, m) == []


def test_heuristic_falls_back_to_exact_search_when_stuck():
    n = 10  # 10! orders > EXACT_SEARCH_LIMIT -> heuristic first
    assert math.factorial(n) > EXACT_SEARCH_LIMIT
    m = line_matrix(n)
    # Point 1 (stop 0, nearest to start) can only be reached from the start and only left to point 10.
    for other in range(2, n + 1):
        cut(m, 1, other, both_ways=False)
        cut(m, other, 1, both_ways=False)
    m[1][n] = m[n][1] = float(n - 1)
    result = optimize_route(m, [2] * n)
    assert result.drivable
    assert unreachable_legs(result.order, m) == []
    assert result.method in ("heuristic", "exact_fallback")


def test_heuristic_result_is_labeled_not_guaranteed():
    result = optimize_route(line_matrix(10), [2] * 10)
    assert result.method == "heuristic" and not result.guaranteed_best
    assert "not guaranteed" in result.description


def test_exact_fallback_on_forced_heuristic_dead_end():
    # Make the greedy first step a trap: start -> stop 0 is cheapest, but stop 0 can only continue to stop 9.
    n = 10
    m = [[float(abs(a - b)) * 10 for b in range(n + 1)] for a in range(n + 1)]
    m[0][1] = 0.5
    for other in range(2, n):
        cut(m, 1, other, both_ways=False)
    result = optimize_route(m, [2] * n)
    assert result.drivable and unreachable_legs(result.order, m) == []


def test_no_drivable_order_keeps_current_order():
    m = line_matrix(3)
    for other in range(4):
        if other != 3:
            cut(m, 3, other)  # stop 2 is cut off from everything
    result = optimize_route(m, [2, 2, 2])
    assert not result.drivable
    assert result.order == [0, 1, 2]
    assert not has_drivable_order(m, 3)


def test_no_drivable_order_under_priorities_but_one_exists_without_them():
    m = line_matrix(2)
    cut(m, 0, 2, both_ways=False)  # the start can't drive straight to stop 1
    result = optimize_route(m, [2, 0])  # stop 1 is Urgent, so it must go first -> impossible
    assert not result.drivable
    assert has_drivable_order(m, 2)  # ...but stop 0 then stop 1 works without priorities


def test_unreachable_return_to_start():
    m = line_matrix(2)
    cut(m, 2, 0, both_ways=False)
    cut(m, 1, 0, both_ways=False)
    assert not optimize_route(m, [2, 2], return_to_start=True).drivable
    assert optimize_route(m, [2, 2], return_to_start=False).drivable


def test_held_karp_skips_unreachable_and_reports_none():
    m = cut(line_matrix(3), 1, 2)
    order, total = held_karp(m, 3)
    assert unreachable_legs(order, m) == [] and total == route_cost(order, m)
    m = line_matrix(2)
    for a in range(3):
        for b in range(3):
            if a != b:
                m[a][b] = INF
    assert held_karp(m, 2) is None


# ---- Research Lab never shows placeholder numbers ---------------------------- #
def test_comparison_marks_undrivable_orders_without_numbers():
    m = cut(line_matrix(4), 1, 2)  # entry order 0,1,2,3 uses the missing connection
    durations = [[v * 60 for v in row] for row in m]
    problem = RouteProblem(m, [2, 2, 2, 2], [1, 2, 3, 4])
    results = {r.approach.key: r for r in run_comparison(problem, durations, include_current=True)}
    entry = results["entry"]
    assert not entry.drivable and entry.missing_legs == [(1, 2)]
    assert entry.distance_m is None and entry.duration_s is None and entry.extra_vs_shortest_m is None
    for key in ("priority", "exact"):
        assert results[key].drivable and math.isfinite(results[key].distance_m)
    assert results["exact"].extra_vs_shortest_m == 0
    for r in results.values():
        for value in (r.distance_m, r.duration_s, r.extra_vs_shortest_m):
            assert value is None or (math.isfinite(value) and value < 1e8)


def test_comparison_when_nothing_is_drivable():
    m = line_matrix(3)
    for other in range(4):
        if other != 2:
            cut(m, 2, other)
    results = run_comparison(RouteProblem(m, [2, 2, 2], [1, 2, 3]))
    assert all(not r.drivable and r.distance_m is None for r in results)
    exact = next(r for r in results if r.approach.key == "exact")
    assert "no drivable order" in exact.method


def test_comparison_reports_failed_priority_search_without_numbers():
    m = line_matrix(2)
    cut(m, 0, 2, both_ways=False)  # Urgent stop 1 can't be reached straight from the start
    results = {r.approach.key: r for r in run_comparison(RouteProblem(m, [2, 0], [1, 2]))}
    priority = results["priority"]
    assert priority.failed and not priority.drivable and priority.distance_m is None
    assert "No drivable order" in priority.method
    assert results["exact"].drivable  # ignoring priorities, 0 then 1 is drivable
