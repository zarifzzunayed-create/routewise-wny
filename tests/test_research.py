import copy
import random
from itertools import permutations

from routewise.models import Location, Stop
from routewise.optimizer import route_cost
from routewise.research import algorithms
from routewise.research.compare import build_problem, run_comparison
from routewise.research.metrics import priority_violations
from routewise.research.problem import RouteProblem
from routewise.research.scenarios import sample_scenario
from routewise.routing import StraightLineRouter


def random_matrix(n, seed):
    rng = random.Random(seed)
    pts = [(rng.random(), rng.random()) for _ in range(n + 1)]
    return [[((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for b in pts] for a in pts]


def brute_force(problem):
    """Check every order that keeps fixed stops in place."""
    best = None
    for order in permutations(range(problem.n)):
        if any(order[p] != p for p in problem.fixed_positions):
            continue
        c = route_cost(list(order), problem.distance_m, problem.return_to_start)
        best = c if best is None else min(best, c)
    return best


def make_problem(n, seed, fixed=(), ranks=None, return_to_start=False):
    return RouteProblem(
        distance_m=random_matrix(n, seed),
        priority_ranks=ranks or [2] * n,
        entry_numbers=list(range(1, n + 1)),
        fixed_positions=frozenset(fixed),
        return_to_start=return_to_start,
    )


def test_exact_matches_brute_force():
    for seed in range(8):
        for fixed in [(), (0,), (2, 5)]:
            for rts in (False, True):
                problem = make_problem(7, seed, fixed, return_to_start=rts)
                order = algorithms.exact_shortest(problem).order
                assert sorted(order) == list(range(7))
                assert all(order[p] == p for p in fixed)
                assert abs(route_cost(order, problem.distance_m, rts) - brute_force(problem)) < 1e-9


def test_exact_is_never_beaten_by_other_approaches():
    for seed in range(10):
        problem = make_problem(10, seed, ranks=[seed % 3, 0, 1, 2, 2, 1, 0, 2, 2, 1])
        results = run_comparison(problem)
        exact = next(r for r in results if r.approach.key == "exact")
        assert all(exact.distance_m <= r.distance_m + 1e-9 for r in results)
        assert exact.extra_vs_shortest_m == 0


def test_every_approach_keeps_fixed_positions():
    problem = make_problem(8, 3, fixed=(1, 4), ranks=[2, 0, 1, 2, 0, 2, 1, 2])
    for result in run_comparison(problem, include_current=True):
        assert sorted(result.order) == list(range(8))
        assert result.order[1] == 1 and result.order[4] == 4, result.approach.name


def test_entry_order_with_fixed_stop():
    problem = RouteProblem(
        distance_m=random_matrix(3, 0), priority_ranks=[2, 2, 2],
        entry_numbers=[3, 2, 1], fixed_positions=frozenset({0}),
    )
    assert algorithms.entry_order(problem).order == [0, 2, 1]  # entry #3 stays first, then #1, #2


def test_nearest_next_stop_on_a_line():
    xs = [0, 5, 1, 3]  # start at 0, stops at 5, 1, 3
    problem = RouteProblem([[abs(a - b) for b in xs] for a in xs], [2, 2, 2], [1, 2, 3])
    assert algorithms.nearest_next_stop(problem).order == [1, 2, 0]


def test_priority_violations():
    ranks = [2, 0, 1]  # Normal, Urgent, High
    assert priority_violations([1, 2, 0], ranks) == 0
    assert priority_violations([0, 1, 2], ranks) == 2  # Normal before Urgent, Normal before High
    assert priority_violations([0, 1, 2], ranks, skip={0}) == 0


def test_priority_aware_has_no_violations_without_locks():
    problem = make_problem(10, 1, ranks=[2, 1, 0, 2, 1, 2, 0, 2, 1, 2])
    result = next(r for r in run_comparison(problem) if r.approach.key == "priority")
    assert result.violations == 0


def test_sample_scenario_comparison_does_not_change_stops():
    start, stops = sample_scenario()
    snapshot = copy.deepcopy(stops)
    points = [start.coords] + [s.location.coords for s in stops]
    distance, duration = StraightLineRouter().distance_and_duration_matrix(points)
    assert duration is None
    results = run_comparison(build_problem(stops, distance, respect_fixed=True, return_to_start=False))
    assert stops == snapshot
    assert [r.approach.key for r in results] == ["entry", "nearest", "priority", "exact"]
    assert all(r.duration_s is None for r in results)
    priorities = {s.priority for s in stops}
    assert priorities == {"Normal", "High", "Urgent"}


def test_build_problem_fixed_positions():
    loc = Location("a", 0, 0, "a", "sample")
    stops = [Stop(loc, 1), Stop(loc, 2, locked=True), Stop(loc, 3, delivered=True)]
    matrix = [[0] * 4 for _ in range(4)]
    assert build_problem(stops, matrix, True, False).fixed_positions == {1, 2}
    assert build_problem(stops, matrix, False, False).fixed_positions == set()
