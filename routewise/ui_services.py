"""Streamlit helpers shared by every page: services, cached lookups, session state, notices.

Together with routewise/ui/, this is the only part of the routewise package
that imports Streamlit. Route logic lives in plain modules (route_session.py,
planning.py, delivery.py, optimizer.py, ...).
"""
from __future__ import annotations

import time

import streamlit as st

from .config import load_settings
from .geocoding import geocode, get_geocoder
from .models import Location, Stop
from .route_session import RouteSession
from .routing import RecentFailures, RouteResult, RoutingError, StraightLineRouter, get_router, preview_route

STRAIGHT_LINE = StraightLineRouter()


# --------------------------------------------------------------------------- #
# Services
# --------------------------------------------------------------------------- #
@st.cache_resource
def get_services():
    """Created once per server start. Restart the app after changing .env."""
    settings = load_settings()
    geocoder, geo_warning = get_geocoder(settings)
    router, route_warning = get_router(settings)
    warnings = [w for w in (geo_warning, route_warning) if w]
    return geocoder, router, warnings


@st.cache_data(ttl=3600, show_spinner=False)
def lookup_address(text: str, _geocoder, geocoder_name: str) -> Location:
    # `geocoder_name` is part of the cache key; `_geocoder` (leading underscore) is not hashed.
    return geocode(text, _geocoder)


@st.cache_data(ttl=3600, show_spinner="Getting road route…")
def road_route(points: tuple, _router) -> RouteResult:
    return _router.route(list(points))


@st.cache_data(ttl=3600, show_spinner="Getting driving times…")
def road_matrix(points: tuple, _router) -> list[list[float]]:
    return _router.matrix(list(points))


@st.cache_data(ttl=3600, show_spinner="Getting road distances and driving times…")
def road_distance_duration_matrix(points: tuple, _router):
    return _router.distance_and_duration_matrix(list(points))


def route_points(start: Location, stops: list[Stop], return_to_start: bool) -> tuple:
    points = [start.coords] + [s.location.coords for s in stops]
    if return_to_start and stops:
        points.append(start.coords)
    return tuple((round(lat, 6), round(lon, 6)) for lat, lon in points)


def optimization_costs(route: RouteSession) -> tuple[list[list[float]], str, str | None]:
    """Cost matrix for the optimizer: (matrix, what it is, warning or None).

    Road driving times when OpenRouteService is configured; straight-line
    distances otherwise, or when the road request fails (with a warning).
    """
    _, router, _ = get_services()
    points = route_points(route.start, route.stops, return_to_start=False)
    if router.is_live:
        try:
            return road_matrix(points, router), "driving times from OpenRouteService", None
        except RoutingError as error:
            warning = f"Driving times unavailable ({error}). Optimized with straight-line distances instead."
            return STRAIGHT_LINE.matrix(list(points)), "straight-line distances (approximate, not road distances)", warning
    return STRAIGHT_LINE.matrix(list(points)), "straight-line distances (approximate, not road distances)", None


def compute_route(start: Location | None, stops: list[Stop], return_to_start: bool) -> RouteResult | None:
    """Route for the planner map, in the current order.

    - With OpenRouteService configured: the road route (geometry follows roads).
      Successful routes are cached by their exact coordinates, so changing the
      start, stops, order or return-to-start setting always asks for a new route.
    - Without it, or if the request fails: a straight-line preview. A failed
      request never reuses an old road line; the reason is in `warnings`.
    """
    if start is None or not stops:
        return None
    _, router, _ = get_services()
    points = route_points(start, stops, return_to_start)
    if not router.is_live:
        return preview_route(list(points))

    failures: RecentFailures = st.session_state.road_route_failures
    now = time.monotonic()
    reason = failures.get(points, now)
    if reason is None:
        try:
            return road_route(points, router)
        except RoutingError as error:
            reason = str(error)
            failures.add(points, reason, now)
    return preview_route(list(points), reason)


def road_route_retry_seconds(start: Location | None, stops: list[Stop], return_to_start: bool) -> int:
    if start is None or not stops:
        return 0
    points = route_points(start, stops, return_to_start)
    return st.session_state.road_route_failures.seconds_until_retry(points, time.monotonic())


def retry_road_route() -> None:
    st.session_state.road_route_failures.clear()


# --------------------------------------------------------------------------- #
# Session state
# --------------------------------------------------------------------------- #
def init_state() -> None:
    """Values shared by all pages. They are not widget keys, so they survive page switches and reruns."""
    ss = st.session_state
    ss.setdefault("route", RouteSession())  # the driver's route: the single source of truth
    ss.setdefault("messages", [])  # notices shown once at the top of the next page run
    ss.setdefault("undo", None)  # the last undoable action, see offer_undo()
    ss.setdefault("editing_stop", None)  # id of the stop whose edit panel is open
    ss.setdefault("planner_view", "Stops")  # Stops / Map switch on narrow screens
    ss.setdefault("road_route_failures", RecentFailures(retry_after_s=60))


def get_route() -> RouteSession:
    return st.session_state.route


def notify(level: str, title: str, detail: str | None = None) -> None:
    """Queue a short notice ("success" | "info" | "warning" | "error"). `detail` is optional plain text."""
    st.session_state.messages.append({"level": level, "title": title, "detail": detail})


def offer_undo(text: str, kind: str, payload, detail: str | None = None) -> None:
    """Remember one undoable action and show it as a notice with an Undo button.

    Kinds: "remove" (RemovedStop), "order" (stop ids), "clear" (ClearedStops), "delivered" (stop id).
    `detail` is optional plain text shown under "Details".
    """
    st.session_state.undo = {"text": text, "kind": kind, "payload": payload, "detail": detail}


def clear_undo() -> None:
    st.session_state.undo = None


def md(text: str) -> str:
    """Escape typed text so it can't be read as Markdown."""
    for char in "\\`*_{}[]()#+-.!|<>$~:":
        text = text.replace(char, "\\" + char)
    return text
