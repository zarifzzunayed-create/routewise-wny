"""Reusable pieces of the RouteWise interface (header, notices, stop rows, status, summary).

Pages compose these; route logic stays in the plain modules. Any text that
came from a driver or a lookup service is escaped before it is shown:
`md()` for Markdown, `html.escape()` for HTML.
"""
from __future__ import annotations

import html

import streamlit as st

from ..delivery import RouteSummary
from ..formatting import format_duration, format_miles
from ..models import Stop
from ..routing import Leg, RouteResult
from ..ui_services import clear_undo, get_route, get_services, md, notify
from .styles import hide_on_narrow_screens

PRIORITY_BADGE_COLORS = {"Urgent": "red", "High": "orange", "Normal": "gray"}

_BRAND_ICON = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="6" cy="18" r="2.2"/><circle cx="18" cy="6" r="2.2"/>'
    '<path d="M8.2 18H15a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h6.8"/></svg>'
)


# --------------------------------------------------------------------------- #
# Header, appearance, data sources
# --------------------------------------------------------------------------- #
def page_header(page: str, status: str | None = None) -> None:
    """Brand, page name and status on the left; data sources and appearance on the right."""
    with st.container(key="rw_header", horizontal=True, vertical_alignment="center", gap="small"):
        subtitle = html.escape(page + (f" · {status}" if status else ""))
        st.markdown(
            f'<div class="rw-brand"><span class="rw-brand__mark">{_BRAND_ICON}</span>'
            f'<div><div class="rw-brand__name">RouteWise WNY</div><div class="rw-brand__page">{subtitle}</div></div></div>',
            unsafe_allow_html=True,
            width="stretch",
        )
        data_source_popover()
        appearance_popover()


def appearance_popover() -> None:
    with st.popover("Appearance", icon=":material/contrast:", help="Light, dark, or follow this device"):
        appearance_buttons()


def appearance_buttons() -> None:
    """System / Light / Dark. Works through Streamlit's own theme setting (see assets/theme_bridge.js)."""
    st.markdown("**Appearance**")
    st.html(
        '<div class="rw-appearance" role="group" aria-label="Appearance">'
        '<button type="button" data-rw-appearance="System" aria-pressed="false">System</button>'
        '<button type="button" data-rw-appearance="Light" aria-pressed="false">Light</button>'
        '<button type="button" data-rw-appearance="Dark" aria-pressed="false">Dark</button>'
        "</div>"
        '<p class="rw-muted" data-rw-appearance-unavailable hidden style="margin:.5rem 0 0">'
        "These buttons need Streamlit's ⋮ menu, which is turned off here.</p>"
    )
    st.caption("System follows your phone or computer. Your choice is saved in this browser. "
               "It's also in the ⋮ menu at the top right.")


def data_source_popover() -> None:
    geocoder, router, config_warnings = get_services()
    live = geocoder.is_live and router.is_live
    label = "Live data" if live else "Preview mode"
    with st.popover(label, icon=":material/cloud_done:" if live else ":material/visibility:",
                    help="Where addresses and routes come from"):
        st.markdown("**Data sources**")
        st.markdown(f"Address lookup: **{md(geocoder.name)}**  \nRouting: **{md(router.name)}**")
        if not geocoder.is_live:
            st.caption("Addresses are matched against a small list of sample Buffalo places with approximate "
                       "locations. You can also type coordinates like 42.8864, -78.8784.")
        if not router.is_live:
            st.caption("Routes are straight lines between stops, not roads, and no driving time is estimated. "
                       "Add an OpenRouteService key to get road routes (see README).")
        for warning in config_warnings:
            st.warning(warning)


# --------------------------------------------------------------------------- #
# Notices and undo
# --------------------------------------------------------------------------- #
ICONS = {"success": ":material/check_circle:", "info": ":material/info:",
         "warning": ":material/warning:", "error": ":material/error:"}


def show_notices(allow_undo: bool = True) -> None:
    """Queued notices (short title, details on demand) and the Undo bar."""
    for message in st.session_state.messages:
        title, detail = message["title"], message.get("detail")
        alert = getattr(st, message["level"])
        if detail and len(detail) <= 120:
            alert(f"**{title}** · {md(detail)}", icon=ICONS[message["level"]])
        else:
            alert(f"**{title}**", icon=ICONS[message["level"]])
            if detail:
                with st.expander("Details"):
                    st.markdown(md(detail))
    st.session_state.messages = []

    undo = st.session_state.undo
    if allow_undo and undo:
        with st.container(key="rwcard_undo"):
            with st.container(horizontal=True, vertical_alignment="center", gap="small", wrap=False):
                st.markdown(f":material/check_circle: {md(undo['text'])}", width="stretch")
                st.button("Undo", icon=":material/undo:", key="undo_button", on_click=_on_undo)
                st.button("", icon=":material/close:", key="undo_dismiss", type="tertiary", on_click=clear_undo,
                          help="Dismiss")
            if undo.get("detail"):
                with st.expander("Details"):
                    st.markdown(md(undo["detail"]))


def _on_undo() -> None:
    undo, route = st.session_state.undo, get_route()
    clear_undo()
    if not undo:
        return
    kind, payload = undo["kind"], undo["payload"]
    if kind == "remove":
        if route.restore_removed(payload):
            notify("info", "Stop restored")
        else:
            notify("warning", "Couldn't restore that stop", "The route is full.")
    elif kind == "order":
        if route.restore_order(payload):
            notify("info", "Previous order restored")
        else:
            notify("warning", "Couldn't undo", "Stops were added or removed since then.")
    elif kind == "clear":
        if route.restore_cleared(payload):
            notify("info", "Route restored")
        else:
            notify("warning", "Couldn't undo", "New stops were added since the route was cleared.")
    elif kind == "delivered":
        route.set_delivered(payload, False)
        notify("info", "Marked pending again")


# --------------------------------------------------------------------------- #
# Small building blocks
# --------------------------------------------------------------------------- #
def section_title(text: str, aside: str | None = None) -> None:
    aside_html = f' <span class="rw-muted" style="font-weight:500">{html.escape(aside)}</span>' if aside else ""
    st.markdown(f'<p class="rw-section-title">{html.escape(text)}{aside_html}</p>', unsafe_allow_html=True)


def step_indicator(steps: list[tuple[str, str]]) -> None:
    """steps = [(label, "done" | "current" | "todo"), ...]"""
    items = []
    for number, (label, state) in enumerate(steps, start=1):
        mark = "✓" if state == "done" else str(number)
        items.append(f'<li class="is-{state}" aria-current="{"step" if state == "current" else "false"}">'
                     f'<span class="rw-steps__n">{mark}</span><span class="rw-steps__label">{html.escape(label)}</span></li>')
    st.markdown(f'<ol class="rw-steps" aria-label="Route setup steps">{"".join(items)}</ol>', unsafe_allow_html=True)


def stop_badges(stop: Stop, is_next: bool = False, show_normal: bool = False) -> str:
    """Status labels as Streamlit badges (theme-aware colors, always with text)."""
    badges = []
    if is_next:
        badges.append(":primary-badge[:material/navigation: Next]")
    if stop.delivered:
        badges.append(":green-badge[:material/check: Delivered]")
    if stop.priority != "Normal" or show_normal:
        badges.append(f":{PRIORITY_BADGE_COLORS[stop.priority]}-badge[{stop.priority}]")
    if stop.locked:
        badges.append(":violet-badge[:material/lock: Locked]")
    return " ".join(badges)


def stop_heading(number: int, stop: Stop, meta: str, is_next: bool = False) -> None:
    """Number chip (same color as its map pin), place name and one line of details."""
    if stop.delivered:
        chip_class, chip_text = "rw-num rw-num--delivered", "✓"
    else:
        chip_class, chip_text = f"rw-num rw-num--{stop.priority.lower()}", str(number)
    if is_next:
        chip_class += " rw-num--next"
    label = f"Stop {number}, {stop.priority} priority" + (", delivered" if stop.delivered else "")
    st.markdown(
        f'<div class="rw-stop"><span class="{chip_class}" role="img" aria-label="{html.escape(label)}">{chip_text}</span>'
        f'<div class="rw-stop__body"><div class="rw-stop__title">{html.escape(stop.location.label)}</div>'
        f'<div class="rw-stop__meta">{html.escape(meta)}</div></div></div>',
        unsafe_allow_html=True,
        width="stretch",
    )


def leg_text(leg: Leg | None, is_road: bool, origin: str = "previous stop") -> str | None:
    if leg is None:
        return None
    if is_road and leg.duration_s is not None:
        return f"{format_miles(leg.distance_m)} · {format_duration(leg.duration_s)} from {origin}"
    return f"≈ {format_miles(leg.distance_m)} straight-line from {origin}"


def view_switch(key: str = "planner_view") -> str:
    """Stops / Map switch shown below 640px. Hides the other panel there; both show on wider screens."""
    with st.container(key="rw_view_switch"):
        st.segmented_control("Show", ["Stops", "Map"], key=f"{key}_widget", label_visibility="collapsed",
                             width="stretch", on_change=_remember_view, args=(key,))
    view = st.session_state[key]
    hide_on_narrow_screens("rw_panel_map" if view == "Stops" else "rw_panel_list")
    return view


def sync_view_switch(key: str = "planner_view") -> None:
    """Call before view_switch(): the shared setting drives the widget (survives page switches)."""
    st.session_state[f"{key}_widget"] = st.session_state[key]


def _remember_view(key: str) -> None:
    value = st.session_state[f"{key}_widget"]
    if value:  # None when the selected option is clicked again
        st.session_state[key] = value


# --------------------------------------------------------------------------- #
# Route status and summary
# --------------------------------------------------------------------------- #
def route_status(route: RouteResult, router_live: bool, retry_seconds: int, on_retry, trip_note: str) -> None:
    """Road route / approximate preview / routing unavailable, compact, with details on demand."""
    if route.is_road_route:
        st.markdown(f":green-badge[:material/route: Road route] OpenRouteService · {md(trip_note)} · no live traffic")
    elif router_live:
        reason = route.warnings[0] if route.warnings else "unknown error"
        st.warning("**Road route unavailable.** The map shows an approximate straight-line preview.",
                   icon=":material/wifi_off:")
        with st.expander("Details and retry"):
            st.markdown(f"OpenRouteService couldn't route {md(trip_note)}: {md(reason)}.")
            st.caption("Distances below are straight lines, not driving estimates, and no driving time is shown.")
            st.button("Retry road route", icon=":material/refresh:", on_click=on_retry, key="retry_route")
            st.caption(f"Retries automatically in about {retry_seconds} s, or as soon as the route changes.")
    else:
        st.markdown(f":gray-badge[:material/straighten: Approximate preview] Straight lines {md(trip_note)}, not roads")


def summary_metrics(summary: RouteSummary, delivering: bool) -> None:
    """The numbers a driver scans: stops left, distance, driving time. Straight-line values are labeled."""
    approx = "" if summary.is_road else "≈ "
    with st.container(horizontal=True, gap="small", key="rw_metrics"):
        st.metric("Stops left", f"{summary.pending} of {summary.total_stops}")
        if delivering and summary.delivered:
            st.metric("Left on the plan", f"{approx}{format_miles(summary.left_distance_m)}",
                      help="Planned legs that lead to stops not yet delivered (plus the drive back, if on). Each leg "
                           "is measured from the stop before it in the plan, not from where you are now: RouteWise "
                           "doesn't know your current location.")
        else:
            st.metric("Planned distance" if summary.is_road else "Straight-line distance",
                      f"{approx}{format_miles(summary.planned_distance_m)}",
                      help="Road distance from OpenRouteService." if summary.is_road
                      else "As the crow flies. Real driving distance is longer.")
        if summary.is_road and summary.planned_duration_s is not None:
            value = summary.left_duration_s if delivering and summary.delivered else summary.planned_duration_s
            st.metric("Driving time" + (" left" if delivering and summary.delivered else ""), format_duration(value),
                      help="OpenRouteService estimate. Excludes live traffic and time spent at each stop.")
    if not summary.is_road:
        st.caption("No driving time without road data.")
