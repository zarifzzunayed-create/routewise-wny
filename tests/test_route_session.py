"""RouteSession, planning outcomes and route summaries: plain Python, no Streamlit."""
import pytest

from routewise.delivery import legs_left, summarize
from routewise.models import MAX_STOPS, Location
from routewise.planning import optimize_session
from routewise.route_session import DELIVER, PLAN, RouteFullError, RouteSession
from routewise.routing import Leg, RouteResult, StraightLineRouter


def loc(name, lat, lon=-78.87):
    return Location(address=f"{name} St", lat=lat, lon=lon, label=name, source="coordinates")


def session(n=3, start=True):
    route = RouteSession()
    if start:
        route.set_start(loc("Start", 42.80))
    for i in range(n):
        route.add_stop(loc(f"S{i + 1}", 42.81 + 0.01 * i))
    return route


def result_for(route, durations=True):
    """A fake road result: leg i ends at stop i; leg distance = 1000 * (i + 1)."""
    count = len(route.stops) + (1 if route.return_to_start else 0)
    legs = [Leg(1000.0 * (i + 1), 60.0 * (i + 1) if durations else None) for i in range(count)]
    return RouteResult(legs=legs, geometry=[], is_road_route=durations, source="test")


# ---- RouteSession ----------------------------------------------------------- #
def test_add_remove_and_undo_keep_ids_and_positions():
    route = session(3)
    removed = route.remove_stop(route.stops[1].id)
    assert [s.location.label for s in route.stops] == ["S1", "S3"]
    assert route.restore_removed(removed)
    assert [s.location.label for s in route.stops] == ["S1", "S2", "S3"]
    assert route.stops[1].id == removed.stop.id


def test_route_full():
    route = session(MAX_STOPS)
    assert route.is_full
    with pytest.raises(RouteFullError):
        route.add_stop(loc("extra", 43.0))


def test_modes_preserve_data():
    route = session(3)
    route.set_priority(route.stops[0].id, "Urgent")
    route.set_locked(route.stops[2].id, True)
    assert route.start_deliveries() and route.effective_mode == DELIVER
    route.set_delivered(route.stops[0].id, True)
    route.edit_route()
    assert route.effective_mode == PLAN
    assert route.stops[0].priority == "Urgent" and route.stops[0].delivered and route.stops[2].locked


def test_cannot_deliver_without_start_or_pending_stops():
    assert not session(2, start=False).start_deliveries()
    route = session(1)
    route.set_delivered(route.stops[0].id, True)
    assert not route.start_deliveries()
    assert route.is_complete


def test_delivery_mode_falls_back_to_planning_without_stops():
    route = session(1)
    route.start_deliveries()
    route.remove_stop(route.stops[0].id)
    assert route.effective_mode == PLAN


def test_clear_and_restore():
    route = session(3)
    route.start_deliveries()
    cleared = route.clear_stops()
    assert route.stops == [] and route.start is not None and route.mode == PLAN
    assert route.restore_cleared(cleared) and len(route.stops) == 3 and route.mode == DELIVER


def test_locked_stops_dont_move_and_others_hop_over():
    route = session(3)
    middle = route.stops[1].id
    route.set_locked(middle, True)
    assert not route.can_move(middle, -1)
    first = route.stops[0].id
    assert route.move(first, 1)
    assert route.order_ids()[2] == first and route.order_ids()[1] == middle


def test_restore_order_refuses_when_stops_changed():
    route = session(3)
    old = route.order_ids()
    route.apply_order([2, 1, 0])
    route.add_stop(loc("S4", 42.9))
    assert not route.restore_order(old)


def test_optimized_flag_follows_changes():
    route = session(3)
    route.mark_optimized()
    assert route.is_optimized
    route.set_priority(route.stops[1].id, "High")
    assert not route.is_optimized


# ---- Planning outcomes ------------------------------------------------------ #
def straight_cost(route):
    points = [route.start.coords] + [s.location.coords for s in route.stops]
    return StraightLineRouter().matrix(points)


def test_optimize_reorders_and_offers_previous_order():
    route = session(3)
    route.apply_order([2, 0, 1])  # scrambled
    previous = route.order_ids()
    outcome = optimize_session(route, straight_cost(route), "straight-line distances")
    assert outcome.level == "success" and outcome.changed and outcome.previous_order == previous
    assert [s.location.label for s in route.stops] == ["S1", "S2", "S3"]
    assert "Exhaustive search" in outcome.detail and route.is_optimized


def test_optimize_already_best():
    route = session(3)
    outcome = optimize_session(route, straight_cost(route), "x")
    assert not outcome.changed and outcome.title == "Already in the best order"


def test_optimize_needs_start_and_two_stops():
    assert optimize_session(session(3, start=False), [[0]], "x").title == "Set a starting location first"
    route = session(1)
    assert optimize_session(route, straight_cost(route), "x").title == "Add at least two stops"


def test_optimize_with_no_drivable_order_keeps_order():
    route = session(3)
    cost = straight_cost(route)
    for other in range(4):
        if other != 2:
            cost[2][other] = cost[other][2] = float("inf")  # stop S2 can't be reached
    before = route.order_ids()
    outcome = optimize_session(route, cost, "driving times")
    assert outcome.level == "error" and not outcome.changed
    assert "S2" in outcome.detail and "Your stop order was not changed" in outcome.detail
    assert route.order_ids() == before


# ---- Summary: what's left on the plan --------------------------------------- #
def test_left_on_plan_in_order():
    route = session(3)
    route.set_delivered(route.stops[0].id, True)
    left = legs_left(route, result_for(route))
    assert [leg.distance_m for leg in left] == [2000.0, 3000.0]


def test_left_on_plan_skips_legs_into_stops_delivered_out_of_order():
    route = session(3)
    route.set_delivered(route.stops[1].id, True)  # stop 2 done, stops 1 and 3 pending
    summary = summarize(route, result_for(route))
    # Legs into stops 1 and 3 only. The old "slice from the first pending stop" counted all three.
    assert summary.left_distance_m == 1000.0 + 3000.0
    assert summary.left_duration_s == 60.0 + 180.0
    assert summary.pending == 2 and summary.delivered == 1


def test_left_on_plan_includes_return_leg_while_stops_remain():
    route = session(2)
    route.return_to_start = True
    route.set_delivered(route.stops[0].id, True)
    assert [leg.distance_m for leg in legs_left(route, result_for(route))] == [2000.0, 3000.0]
    route.set_delivered(route.stops[1].id, True)
    assert legs_left(route, result_for(route)) == []


def test_no_driving_time_without_road_data():
    route = session(2)
    summary = summarize(route, result_for(route, durations=False))
    assert summary.planned_duration_s is None and summary.left_duration_s is None and not summary.is_road
