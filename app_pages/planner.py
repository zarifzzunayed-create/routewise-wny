"""Route Planner page: the driver's main screen.

Two states (see routewise/route_session.py):
  Planning    1 Set start · 2 Add stops · 3 Optimize · 4 Start deliveries
  Delivering  next stop with Navigate and Mark delivered, progress, remaining stops

This file only arranges the screen and connects buttons to route operations.
Route logic: routewise/route_session.py, planning.py, delivery.py.
Reusable pieces: routewise/ui/components.py and routewise/ui/stop_list.py.
"""
from __future__ import annotations

import html

import streamlit as st

from routewise.delivery import leg_into, summarize
from routewise.formatting import format_duration, format_miles
from routewise.map_view import build_map
from routewise.models import MAX_STOPS
from routewise.navigation import apple_maps_link, google_maps_link, google_maps_route_link, waze_link
from routewise.planning import optimize_session
from routewise.route_session import DELIVER, RouteFullError
from routewise.sample_data import SAMPLE_PLACES, SAMPLE_ROUTE_NAMES, SAMPLE_START_NAME, sample_location
from routewise.ui import components as ui
from routewise.ui import stop_list
from routewise.ui_services import (
    clear_undo,
    compute_route,
    get_route,
    get_services,
    md,
    notify,
    offer_undo,
    optimization_costs,
    retry_road_route,
    road_route_retry_seconds,
)

_, ROUTER, _ = get_services()
ss = st.session_state
route = get_route()
ss.setdefault("changing_start", False)


# =========================================================================== #
# Callbacks (run before the page is redrawn)
# =========================================================================== #
def on_set_start():
    location = stop_list.find_location(ss.start_input)
    if location:
        route.set_start(location)
        ss.start_input = ""
        ss.changing_start = False
        notify("success", "Start set", f"{location.label} · {location.source_description}.")


def on_change_start(show: bool):
    ss.changing_start = show


def on_add_stop():
    location = stop_list.find_location(ss.new_stop_input)
    if not location:
        return
    try:
        route.add_stop(location)
    except RouteFullError as error:
        notify("warning", "Route is full", str(error))
        return
    ss.new_stop_input = ""
    notify("success", f"Stop {len(route.stops)} added", f"{location.label} · {location.source_description}.")


def on_optimize():
    cost, basis, warning = optimization_costs(route)
    if warning:
        notify("warning", "Driving times unavailable", warning)
    outcome = optimize_session(route, cost, basis)
    if outcome.changed and outcome.previous_order:
        offer_undo(f"{outcome.title}.", "order", outcome.previous_order, detail=outcome.detail)
    else:
        notify(outcome.level, outcome.title, outcome.detail)


def on_reset_priorities():
    route.reset_priorities()
    notify("info", "Priorities reset", "Every stop is Normal priority again.")


def on_restore_entry_order():
    previous = route.order_ids()
    route.restore_entry_order()
    offer_undo("Stops are back in the order you entered them.", "order", previous)


def on_return_toggle():
    route.return_to_start = ss.return_to_start_toggle


def on_load_sample():
    route.load(sample_location(SAMPLE_START_NAME), [sample_location(name) for name in SAMPLE_ROUTE_NAMES])
    ss.editing_stop = None
    clear_undo()
    notify("info", "Sample route loaded", "Buffalo landmarks with approximate locations (demo data).")


def on_clear_route():
    cleared = route.clear_stops()
    ss.editing_stop = None
    offer_undo(f"Route cleared: {len(cleared.stops)} stops removed. The start location was kept.", "clear", cleared)


def on_start_deliveries():
    if route.start_deliveries():
        ss.editing_stop = None
        ss.planner_view = "Stops"
        clear_undo()  # keep the delivery screen focused


def on_edit_route():
    route.edit_route()


# =========================================================================== #
# Pieces of the screen
# =========================================================================== #
def sample_tools(key_suffix: str):
    st.button("Load sample route", key=f"load_sample_{key_suffix}", icon=":material/map:", on_click=on_load_sample,
              help="10 Buffalo landmarks with approximate locations. Replaces the current route.")


def empty_state():
    with st.container(key="rwcard_welcome"):
        st.markdown(
            '<div class="rw-eyebrow">Welcome</div>'
            '<p class="rw-state__title">Plan your first route</p>'
            '<p class="rw-state__text">Set where you start, add up to 10 delivery addresses, and RouteWise puts them '
            "in an efficient order. Then follow the next stop and tap Navigate.</p>",
            unsafe_allow_html=True,
        )
        sample_tools("welcome")


def setup_steps():
    has_start, count = route.start is not None, len(route.stops)
    done = [has_start, count >= 1, route.is_optimized or count == 1, False]
    current = done.index(False)
    labels = ["Set start", "Add stops", "Optimize", "Start deliveries"]
    ui.step_indicator([(label, "done" if done[i] else "current" if i == current else "todo")
                       for i, label in enumerate(labels)])


def start_card():
    with st.container(key="rwcard_start"):
        ui.section_title("Start")
        if route.start and not ss.changing_start:
            with st.container(horizontal=True, vertical_alignment="top", gap="small", wrap=False):
                st.markdown(
                    f'<div class="rw-stop"><span class="rw-num rw-num--start" aria-label="Start">S</span>'
                    f'<div class="rw-stop__body"><div class="rw-stop__title">{html.escape(route.start.label)}</div>'
                    f'<div class="rw-stop__meta">{html.escape(route.start.address)} · '
                    f"{html.escape(route.start.source_description)}</div></div></div>",
                    unsafe_allow_html=True, width="stretch",
                )
                st.button("Change", key="change_start", icon=":material/edit_location_alt:",
                          on_click=on_change_start, args=(True,))
            return
        with st.form("start_form", border=False):
            st.text_input("Starting location", key="start_input",
                          placeholder="Restaurant address, place name, or lat, lon")
            with st.container(horizontal=True, gap="small"):
                st.form_submit_button("Set start", type="primary", icon=":material/check:", on_click=on_set_start)
                if route.start:
                    st.form_submit_button("Cancel", on_click=on_change_start, args=(False,))


def stops_card(result):
    count = len(route.stops)
    with st.container(key="rwcard_stops"):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            ui.section_title("Stops", f"{count} of {MAX_STOPS}")
            st.space("stretch")
            st.button("Optimize route", key="optimize", icon=":material/auto_awesome:", type="primary",
                      on_click=on_optimize, disabled=count < 2 or route.start is None,
                      help="Urgent first, then High, then Normal, then the lowest-cost order within those rules. "
                           "Locked and delivered stops stay in place. The result says which search method was used.")
        if route.delivered_count:
            st.caption(f"{route.delivered_count} of {count} delivered. Delivered stops stay in place when you optimize; "
                       "open a stop's Edit panel to mark it pending.")
        if not count:
            st.caption("No stops yet. Add the first delivery address below.")
        stop_list.planning_rows(route, result)

        if route.is_full:
            st.caption(f"This route has the maximum of {MAX_STOPS} stops. Remove one to add another.")
        else:
            with st.form("add_form", border=False):
                st.text_input("Add a delivery address", key="new_stop_input",
                              placeholder="e.g. 999 Broadway, Buffalo, NY  ·  or  42.89, -78.84")
                st.form_submit_button("Add stop", icon=":material/add_location_alt:", on_click=on_add_stop,
                                      type="secondary" if count else "primary")


def route_tools():
    ss.return_to_start_toggle = route.return_to_start  # the widget mirrors the route setting
    with st.expander("Route options", icon=":material/tune:"):
        st.toggle("Return to start at the end", key="return_to_start_toggle", on_change=on_return_toggle,
                  help="Include the drive back to your start in the map, distance and optimization.")
        with st.container(horizontal=True, gap="small"):
            st.button("Reset priorities", key="reset_priorities", on_click=on_reset_priorities,
                      disabled=not route.stops, help="Set every stop back to Normal.")
            st.button("Restore entry order", key="restore_order", on_click=on_restore_entry_order,
                      disabled=not route.stops, help="Put stops back in the order you added them (ignores locks).")
        st.divider()
        # The key follows the stop list, so the confirmation closes once the route is cleared or restored.
        with st.popover("Clear route…", icon=":material/delete_sweep:", disabled=not route.stops,
                        key=f"clear_popover_{len(route.stops)}_{route.next_entry_number}"):
            st.markdown(f"Remove all **{len(route.stops)}** stops? Your start location stays.")
            st.button("Clear route", key="confirm_clear", type="primary", on_click=on_clear_route)


def start_deliveries_button():
    with st.container(key="rw_start_deliveries"):
        st.button("Start deliveries", key="start_deliveries", icon=":material/play_arrow:", type="primary",
                  width="stretch", on_click=on_start_deliveries, disabled=not route.can_start_deliveries)
    if not route.start:
        st.caption("Set a starting location and add stops to begin.")
    elif not route.stops:
        st.caption("Add at least one stop to begin.")
    elif len(route.stops) > 1 and not route.is_optimized:
        st.caption("Tip: optimize first for an efficient order. You can still edit the route later.")


def map_panel(result, next_index):
    with st.container(key="rw_panel_map"):
        if result:
            trip = "for the current order" + (", including the drive back to start" if route.return_to_start else "")
            ui.route_status(result, ROUTER.is_live, road_route_retry_seconds(route.start, route.stops, route.return_to_start),
                            retry_road_route, trip)
        fmap = build_map(route.start, route.stops, result, next_index)
        # The map HTML is built by us; all text from drivers or lookup services is escaped in map_view.py.
        st.iframe(fmap.get_root().render(), height=500)
        line = ("solid line = road route" if result and result.is_road_route
                else "dashed line = approximate preview, not roads")
        st.caption(f"S = start · numbers = stop order (gray Normal, amber High, red Urgent) · ✓ delivered · "
                   f"ringed pin = next stop · {line}")


def next_stop_card(result):
    index = route.next_index
    stop = route.stops[index]
    with st.container(key="rwcard_next"):
        address = stop.address if stop.address != stop.location.label else stop.location.source_description
        st.markdown(
            f'<div class="rw-eyebrow">Next stop · {index + 1} of {len(route.stops)}</div>'
            f'<div class="rw-hero__title">{html.escape(stop.location.label)}</div>'
            f'<div class="rw-hero__address">{html.escape(address)}</div>',
            unsafe_allow_html=True,
        )
        badges = ui.stop_badges(stop)
        leg = ui.leg_text(leg_into(route, result, index), bool(result and result.is_road_route),
                          "the start" if index == 0 else "the previous stop in the plan")
        line = " · ".join(part for part in [badges, md(leg) if leg else ""] if part)
        if line:
            st.markdown(line)
        with st.container(key="rw_navigate"):
            st.link_button("Navigate", google_maps_link(stop.location), type="primary", icon=":material/navigation:",
                           width="stretch", help="Opens Google Maps with directions from where you are.")
        with st.container(key="rw_deliver"):
            st.button("Mark delivered", key="mark_next_delivered", icon=":material/check:", width="stretch",
                      on_click=stop_list.on_mark_delivered, args=(stop.id,))
        remaining = [s.location for s in route.stops if not s.delivered]
        links = [f"[Apple Maps]({apple_maps_link(stop.location)})", f"[Waze]({waze_link(stop.location)})"]
        if len(remaining) > 1:
            links.append(f"[All remaining stops in Google Maps]({google_maps_route_link(remaining)})")
        st.caption("Also open in: " + " · ".join(links))
        if stop.location.is_sample:
            st.caption("Sample location: navigation apps look up the street address themselves.")


def completion_card(summary):
    with st.container(key="rwcard_done"):
        totals = ""
        if summary:
            approx = "" if summary.is_road else "≈ "
            totals = f"Planned route: {approx}{format_miles(summary.planned_distance_m)}"
            if summary.planned_duration_s is not None:
                totals += f" · {format_duration(summary.planned_duration_s)} driving"
            if not summary.is_road:
                totals += " (straight-line estimate)"
        st.markdown(
            '<div class="rw-eyebrow">Route complete</div>'
            f'<p class="rw-state__title">All {len(route.stops)} stops delivered</p>'
            f'<p class="rw-state__text">{html.escape(totals)}</p>',
            unsafe_allow_html=True,
        )
        with st.container(horizontal=True, gap="small"):
            st.button("Start a new route", key="new_route", icon=":material/add_road:", type="primary",
                      on_click=on_clear_route, help="Clears the stops and keeps your start. You can undo this.")
            st.button("Back to planning", key="back_to_planning", icon=":material/edit:", on_click=on_edit_route)


def progress_card(summary):
    with st.container(key="rwcard_progress"):
        st.progress(route.delivered_count / len(route.stops),
                    text=f"{route.delivered_count} of {len(route.stops)} delivered")
        if summary:
            ui.summary_metrics(summary, delivering=True)


# =========================================================================== #
# Layout
# =========================================================================== #
with st.sidebar:
    st.markdown("**Demo data**")
    sample_tools("sidebar")
    with st.expander("Sample addresses"):
        st.caption("In preview mode, type any of these names (or part of one). Locations are approximate.")
        for name, address, _, _ in SAMPLE_PLACES:
            st.markdown(f"- **{md(name)}** · {md(address)}")

mode = route.effective_mode
result = compute_route(route.start, route.stops, route.return_to_start)
summary = summarize(route, result)

if mode == DELIVER:
    status = "Route complete" if route.is_complete else f"Delivering · {route.delivered_count} of {len(route.stops)} done"
else:
    status = "Planning" + (f" · {len(route.stops)} stop{'s' if len(route.stops) != 1 else ''}" if route.stops else "")
ui.page_header("Route planner", status)
ui.show_notices()

if mode == DELIVER:
    with st.container(key="rw_modebar", horizontal=True, vertical_alignment="center", gap="small"):
        ui.section_title("Deliveries", status.replace("Delivering · ", ""))
        st.space("stretch")
        st.button("Edit route", key="edit_route", icon=":material/edit:", on_click=on_edit_route,
                  help="Back to planning. Stops, priorities and delivery status are kept.")
    list_col, map_col = st.columns([1, 1], gap="medium")
    with list_col:
        if route.is_complete:
            completion_card(summary)
        else:
            next_stop_card(result)
        progress_card(summary)
        ui.sync_view_switch()
        ui.view_switch()
        with st.container(key="rw_panel_list"):
            ui.section_title("All stops")
            stop_list.delivery_rows(route, result)
    with map_col:
        map_panel(result, route.next_index)
else:
    if route.start is None and not route.stops:
        empty_state()
    setup_steps()
    list_col, map_col = st.columns([1, 1], gap="medium")
    with list_col:
        ui.sync_view_switch()
        ui.view_switch()
        with st.container(key="rw_panel_list"):
            start_card()
            stops_card(result)
            route_tools()
            start_deliveries_button()
    with map_col:
        if summary:
            with st.container(key="rw_plan_summary"):
                ui.summary_metrics(summary, delivering=False)
        map_panel(result, route.next_index if route.delivered_count else None)
