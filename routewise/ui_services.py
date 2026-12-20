"""Streamlit helpers shared by every page: services, cached lookups, session state.

This is the only routewise module that imports Streamlit (besides the pages).
"""
from __future__ import annotations

import time

import streamlit as st

from .config import load_settings
from .geocoding import geocode, get_geocoder
from .models import Location, Stop
from .routing import RecentFailures, RouteResult, RoutingError, StraightLineRouter, get_router, preview_route

PRIORITY_BADGES = {"Normal": "🔵 Normal", "High": "🟠 High", "Urgent": "🔴 Urgent"}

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


def compute_route(start: Location | None, stops: list[Stop], return_to_start: bool) -> RouteResult | None:
    """Route for the planner map, in the planner's current order.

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
    """Values shared by all pages. They are not widget keys, so they survive page switches."""
    ss = st.session_state
    ss.setdefault("stops", [])  # list[Stop] in delivery order
    ss.setdefault("start", None)  # Location | None
    ss.setdefault("next_entry_number", 1)
    ss.setdefault("messages", [])  # (level, text) shown once at the top of the page
    ss.setdefault("route_return_to_start", False)
    ss.setdefault("road_route_failures", RecentFailures(retry_after_s=60))


def flash(level: str, text: str) -> None:
    st.session_state.messages.append((level, text))


def show_messages() -> None:
    for level, text in st.session_state.messages:
        getattr(st, level)(text)
    st.session_state.messages = []


def md(text: str) -> str:
    """Escape typed text so it can't be read as Markdown."""
    for char in "\\`*_{}[]()#+-.!|<>$~":
        text = text.replace(char, "\\" + char)
    return text


def mobile_css() -> None:
    st.html(
        """
        <style>
          .block-container {padding-top: 2rem; padding-bottom: 3rem;}
          @media (max-width: 640px) {
            .block-container {padding-left: 0.75rem; padding-right: 0.75rem; padding-top: 1rem;}
            h1 {font-size: 1.9rem !important;}
          }
        </style>
        """
    )


def data_sources_sidebar() -> None:
    geocoder, router, config_warnings = get_services()
    with st.sidebar:
        st.header("Data sources")
        st.markdown(f"**Address lookup:** {geocoder.name}")
        st.markdown(f"**Routing:** {router.name}")
        if not router.is_live:
            st.caption("Distances are straight lines between stops. No driving times are shown. See README to add a routing key.")
        for warning in config_warnings:
            st.warning(warning)
