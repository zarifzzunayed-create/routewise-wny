"""Route summary numbers for the driver: progress, planned totals, what's left (no Streamlit).

About "left on the plan": RouteWise doesn't know where the vehicle is. So the
remaining distance and time are the planned legs that lead to stops not yet
delivered (plus the drive back to the start when that's on). Each leg is
measured from the stop before it in the plan, not from the driver's position.

This matters when stops are delivered out of order. Example: stops 1 and 3
pending, stop 2 delivered. The legs into stops 1 and 3 count; the leg into
stop 2 doesn't. (The old calculation sliced every leg from the first pending
stop onward, so it also counted the leg into delivered stop 2.)
"""
from __future__ import annotations

from dataclasses import dataclass

from .routing import Leg, RouteResult
from .route_session import RouteSession


@dataclass
class RouteSummary:
    total_stops: int
    delivered: int
    is_road: bool  # True only when a routing service calculated the legs
    planned_distance_m: float  # whole route, in the current order
    planned_duration_s: float | None  # None when no driving-time data exists
    left_distance_m: float  # legs into pending stops (+ return leg)
    left_duration_s: float | None

    @property
    def pending(self) -> int:
        return self.total_stops - self.delivered

    @property
    def progress(self) -> float:
        return self.delivered / self.total_stops if self.total_stops else 0.0


def legs_left(route: RouteSession, result: RouteResult) -> list[Leg]:
    """Planned legs that still lie ahead: each leg ending at a pending stop, plus the return leg."""
    legs = []
    for index, stop in enumerate(route.stops):
        if not stop.delivered and index < len(result.legs):
            legs.append(result.legs[index])  # leg i ends at stop i
    if route.return_to_start and route.pending_count and len(result.legs) > len(route.stops):
        legs.append(result.legs[len(route.stops)])
    return legs


def leg_into(route: RouteSession, result: RouteResult | None, stop_index: int) -> Leg | None:
    """The planned leg that arrives at stops[stop_index] (from the previous stop, or the start)."""
    if result is None or stop_index >= len(result.legs):
        return None
    return result.legs[stop_index]


def summarize(route: RouteSession, result: RouteResult | None) -> RouteSummary | None:
    if result is None or not route.stops:
        return None
    left = legs_left(route, result)
    durations_known = result.is_road_route and all(leg.duration_s is not None for leg in result.legs)
    return RouteSummary(
        total_stops=len(route.stops),
        delivered=route.delivered_count,
        is_road=result.is_road_route,
        planned_distance_m=result.total_distance_m,
        planned_duration_s=result.total_duration_s if durations_known else None,
        left_distance_m=sum(leg.distance_m for leg in left),
        left_duration_s=sum(leg.duration_s for leg in left) if durations_known else None,
    )
