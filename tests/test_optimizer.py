import random

from routewise.optimizer import optimize_order, route_cost


def line_matrix(xs):
    """Cost matrix for points on a straight line: point 0 is the start at xs[0]."""
    return [[abs(a - b) for b in xs] for a in xs]


def test_route_cost_open_and_round_trip():
    cost = line_matrix([0, 1, 3])  # start at 0, stop0 at 1, stop1 at 3
    assert route_cost([0, 1], cost) == 3
    assert route_cost([1, 0], cost) == 3 + 2
    assert route_cost([0, 1], cost, return_to_start=True) == 3 + 3


def test_exact_search_finds_line_order():
    positions = [4, 1, 5, 2, 3]  # stop i sits at x = positions[i]
    cost = line_matrix([0] + positions)
    order = optimize_order(cost, [2] * len(positions))
    assert [positions[i] for i in order] == [1, 2, 3, 4, 5]


def test_heuristic_finds_line_order_for_ten_stops():
    positions = list(range(1, 11))
    random.Random(7).shuffle(positions)
    cost = line_matrix([0] + positions)
    order = optimize_order(cost, [2] * 10)  # 10! orders -> heuristic path
    assert [positions[i] for i in order] == list(range(1, 11))


def test_result_is_never_worse_than_current_order():
    rng = random.Random(1)
    for _ in range(20):
        pts = [(rng.random(), rng.random()) for _ in range(11)]
        cost = [[((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for b in pts] for a in pts]
        order = optimize_order(cost, [2] * 10)
        assert sorted(order) == list(range(10))
        assert route_cost(order, cost) <= route_cost(list(range(10)), cost) + 1e-9


def test_urgent_then_high_then_normal():
    positions = [1, 2, 3, 4, 5]
    cost = line_matrix([0] + positions)
    ranks = [2, 2, 1, 2, 0]  # stop 4 Urgent, stop 2 High
    order = optimize_order(cost, ranks)
    assert order[0] == 4
    assert order[1] == 2
    # From x=3, the shortest way through the Normal stops is 4 -> 2 -> 1.
    assert [positions[i] for i in order[2:]] == [4, 2, 1]


def test_locked_stop_keeps_its_position():
    positions = [5, 1, 4, 2, 3]
    cost = line_matrix([0] + positions)
    order = optimize_order(cost, [2] * 5, fixed_positions={0})
    assert order[0] == 0  # the stop at x=5 stays first
    assert sorted(order) == list(range(5))


def test_locked_stop_and_priority_together():
    positions = [1, 2, 3, 4, 5]
    cost = line_matrix([0] + positions)
    ranks = [2, 2, 2, 2, 0]
    order = optimize_order(cost, ranks, fixed_positions={0})
    assert order[0] == 0  # locked wins
    assert order[1] == 4  # urgent takes the first free position


def test_nothing_to_optimize():
    cost = line_matrix([0, 1, 2])
    assert optimize_order(cost, [2, 2], fixed_positions={0, 1}) == [0, 1]
    assert optimize_order(line_matrix([0, 1]), [2]) == [0]
    assert optimize_order([[0]], []) == []


def test_return_to_start_counts_drive_back():
    # Start at 0, stops at -1 and +3. Open route: -1 then 3 costs 1 + 4 = 5,
    # 3 then -1 costs 3 + 4 = 7. Round trip: both cost 8, so open-route logic wins.
    cost = line_matrix([0, -1, 3])
    assert optimize_order(cost, [2, 2]) == [0, 1]
    order = optimize_order(cost, [2, 2], return_to_start=True)
    assert route_cost(order, cost, True) == 8
