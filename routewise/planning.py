"""Optimize a RouteSession and explain the result in plain words (no Streamlit).

The page fetches a cost matrix (road driving times or straight-line distances)
and passes it here together with a short description of where it came from.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .models import PRIORITY_RANK
from .optimizer import has_drivable_order, optimize_route, route_cost
from .reachability import describe_unreachable
from .route_session import RouteSession

RULES = "Urgent and High stops go first; locked and delivered stops stayed in place."


@dataclass
class OptimizeOutcome:
    level: str  # "success" | "info" | "error"
    title: str  # short message, e.g. "Route optimized"
    detail: str  # plain-text explanation (no Markdown)
    changed: bool  # True if the stop order changed
    previous_order: list[str] | None = None  # stop ids before, for Undo
    method: str | None = None  # optimizer method, when an order was found


def optimize_session(route: RouteSession, cost: list[list[float]], basis: str) -> OptimizeOutcome:
    """Reorder `route.stops` in place. `basis` says what the costs are, e.g. "driving times from OpenRouteService"."""
    stops = route.stops
    if route.start is None:
        return OptimizeOutcome("info", "Set a starting location first", "The route starts there.", False)
    if len(stops) < 2:
        return OptimizeOutcome("info", "Add at least two stops", "There is nothing to reorder yet.", False)

    rts = route.return_to_start
    fixed = {i for i, s in enumerate(stops) if s.locked or s.delivered}
    ranks = [PRIORITY_RANK[s.priority] for s in stops]
    result = optimize_route(cost, ranks, fixed, rts)

    if not result.drivable:
        names = ["Start"] + [f"Stop {i + 1} ({s.location.label})" for i, s in enumerate(stops)]
        detail = describe_unreachable(cost, names) or "Some connections have no road route."
        delivered = {i for i, s in enumerate(stops) if s.delivered}
        if has_drivable_order(cost, len(stops), delivered, rts):
            hint = "A drivable order exists if you change priorities or unlock stops."
        else:
            back = " (including the drive back to start)" if rts else ""
            hint = f"No order of these stops can be driven{back}. Check the addresses listed, or remove the stop that can't be reached."
        return OptimizeOutcome("error", "No drivable route found", f"{detail} {hint} Your stop order was not changed.", False)

    previous = route.order_ids()
    before = route_cost(list(range(len(stops))), cost, rts)
    changed = result.order != list(range(len(stops)))
    route.apply_order(result.order)
    route.mark_optimized()

    explanation = f"Based on {basis}. {result.description} {RULES}"
    if not math.isfinite(before):
        return OptimizeOutcome("success", "Route optimized",
                               f"Your previous order used a connection with no road route; the new order avoids it. {explanation}",
                               changed, previous, result.method)
    if changed and result.cost < before - 1:
        return OptimizeOutcome("success", "Route optimized", explanation, True, previous, result.method)
    if changed:
        return OptimizeOutcome("info", "Stops reordered by priority",
                               f"No lower-cost order was found, but the order changed to follow priorities. {explanation}",
                               True, previous, result.method)
    title = "Already in the best order" if result.guaranteed_best else "No better order found"
    return OptimizeOutcome("info", title, explanation, False, None, result.method)
