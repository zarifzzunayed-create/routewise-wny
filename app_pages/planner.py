"""Route Planner page: plan and run a delivery route with up to 10 stops.

How this file is organized:
  1. Setup      - shared services and session state (see routewise/ui_services.py)
  2. Callbacks  - functions that run when the driver clicks a button
  3. Layout     - what is drawn on the page
"""
from __future__ import annotations

import math

import streamlit as st

from routewise import stops as stop_ops
from routewise.formatting import format_duration, format_miles
from routewise.geocoding import GeocodingError
from routewise.map_view import build_map
from routewise.models import MAX_STOPS, PRIORITIES, PRIORITY_RANK, Location, Stop
from routewise.navigation import apple_maps_link, google_maps_link, google_maps_route_link, waze_link
from routewise.optimizer import has_drivable_order, optimize_route, route_cost
from routewise.reachability import describe_unreachable
from routewise.routing import RoutingError
from routewise.sample_data import SAMPLE_PLACES, SAMPLE_ROUTE_NAMES, SAMPLE_START_NAME, sample_location
from routewise.ui_services import (
    PRIORITY_BADGES,
    STRAIGHT_LINE,
    compute_route,
    flash,
    get_services,
    lookup_address,
    md,
    mobile_css,
    retry_road_route,
    road_matrix,
    road_route_retry_seconds,
    route_points,
    show_messages,
)

# =========================================================================== #
# 1. Setup
# =========================================================================== #
GEOCODER, ROUTER, _ = get_services()
ss = st.session_state


def find_index(stop_id: str) -> int | None:
    for index, stop in enumerate(ss.stops):
        if stop.id == stop_id:
            return index
    return None


# =========================================================================== #
# 2. Callbacks (run before the page is redrawn)
# =========================================================================== #
def find_location(text: str) -> Location | None:
    try:
        return lookup_address(text, GEOCODER, GEOCODER.name)
    except GeocodingError as error:
        flash("error", str(error))
        return None


def on_set_start():
    location = find_location(ss.start_input)
    if location:
        ss.start = location
        ss.start_input = ""
        flash("success", f"Start set to {location.label} — {location.source_description}.")


def on_add_stop():
    if len(ss.stops) >= MAX_STOPS:
        flash("warning", f"A route can have at most {MAX_STOPS} stops.")
        return
    location = find_location(ss.new_stop_input)
    if location:
        ss.stops.append(Stop(location=location, entry_number=ss.next_entry_number))
        ss.next_entry_number += 1
        ss.new_stop_input = ""
        flash("success", f"Added stop {len(ss.stops)}: {location.label}.")


def on_edit_stop(stop_id: str):
    index = find_index(stop_id)
    location = find_location(ss[f"edit_{stop_id}"])
    if index is not None and location:
        ss.stops[index].location = location
        ss[f"edit_{stop_id}"] = location.address
        flash("success", f"Stop {index + 1} updated to {location.label}.")


def on_remove_stop(stop_id: str):
    index = find_index(stop_id)
    if index is not None:
        removed = ss.stops.pop(index)
        flash("info", f"Removed {removed.location.label}.")


def on_move(stop_id: str, direction: int):
    index = find_index(stop_id)
    if index is not None:
        stop_ops.move_stop(ss.stops, index, direction)


def on_priority_change(stop_id: str):
    value = ss[f"priority_{stop_id}"]
    index = find_index(stop_id)
    if index is not None and value in PRIORITIES:  # None = driver clicked the selected option again
        ss.stops[index].priority = value


def on_lock_change(stop_id: str):
    index = find_index(stop_id)
    if index is not None:
        ss.stops[index].locked = ss[f"lock_{stop_id}"]


def on_delivered_change(stop_id: str):
    index = find_index(stop_id)
    if index is not None:
        ss.stops[index].delivered = ss[f"delivered_{stop_id}"]


def on_mark_next_delivered():
    index = stop_ops.next_stop_index(ss.stops)
    if index is not None:
        ss.stops[index].delivered = True
        flash("success", f"Stop {index + 1} marked delivered.")


def on_optimize():
    if ss.start is None:
        flash("warning", "Set a starting location before optimizing.")
        return
    if len(ss.stops) < 2:
        flash("info", "Add at least two stops to optimize.")
        return
    points = route_points(ss.start, ss.stops, return_to_start=False)
    cost, basis = None, "straight-line distances (approximate, not road distances)"
    if ROUTER.is_live:
        try:
            cost, basis = road_matrix(points, ROUTER), "driving times from OpenRouteService"
        except RoutingError as error:
            flash("warning", f"Couldn't get driving times ({error}). Optimized with straight-line distances instead.")
    if cost is None:
        cost = STRAIGHT_LINE.matrix(list(points))

    stops, rts = ss.stops, ss.route_return_to_start
    fixed = {i for i, s in enumerate(stops) if s.locked or s.delivered}
    ranks = [PRIORITY_RANK[s.priority] for s in stops]
    result = optimize_route(cost, ranks, fixed, rts)

    if not result.drivable:
        # Every order allowed by the priorities and locks needs a connection with no road.
        names = ["Start"] + [f"Stop {i + 1} ({md(s.location.label)})" for i, s in enumerate(stops)]
        detail = describe_unreachable(cost, names) or "Some connections have no road route."
        delivered = {i for i, s in enumerate(stops) if s.delivered}
        if has_drivable_order(cost, len(stops), delivered, rts):
            hint = "A drivable order exists if you change priorities or unlock stops."
        else:
            hint = "No order of these stops can be driven" + (" (including the drive back to start)" if rts else "") + \
                   ". Check the addresses listed, or remove the stop that can't be reached."
        flash("error", f"Couldn't find a drivable route. {detail} {hint} Your stop order was not changed.")
        return

    before = route_cost(list(range(len(stops))), cost, rts)
    ss.stops = [stops[i] for i in result.order]
    rules = "Urgent and High stops go first; locked and delivered stops stayed in place."
    if not math.isfinite(before):
        flash("success", f"Route optimized using {basis}. Your previous order used a connection with no road route; "
                         f"the new order avoids it. {result.description} {rules}")
    elif result.cost < before - 1:
        flash("success", f"Route optimized using {basis}. {result.description} {rules}")
    else:
        flash("info", f"No lower-cost order found using {basis}; the order may have changed to respect priorities. "
                      f"{result.description} {rules}")


def on_reset_priorities():
    stop_ops.reset_priorities(ss.stops)
    flash("info", "All priorities reset to Normal.")


def on_restore_entry_order():
    stop_ops.restore_entry_order(ss.stops)
    flash("info", "Stops are back in the order you entered them.")


def on_load_sample():
    ss.start = sample_location(SAMPLE_START_NAME)
    ss.stops = [Stop(location=sample_location(name), entry_number=i + 1) for i, name in enumerate(SAMPLE_ROUTE_NAMES)]
    ss.next_entry_number = len(ss.stops) + 1
    flash("info", "Loaded a SAMPLE route of Buffalo landmarks (demo data, approximate locations).")


def on_clear_all():
    ss.stops = []
    ss.next_entry_number = 1
    flash("info", "All stops cleared.")


def on_return_toggle():
    ss.route_return_to_start = ss.return_to_start_toggle


# =========================================================================== #
# 3. Layout
# =========================================================================== #
mobile_css()

stops: list[Stop] = ss.stops
start: Location | None = ss.start
next_index = stop_ops.next_stop_index(stops)
route = compute_route(start, stops, ss.route_return_to_start)

# ---- Sidebar: demo tools --------------------------------------------------- #
with st.sidebar:
    st.divider()
    st.header("Demo")
    st.button("Load sample route", on_click=on_load_sample, width="stretch")
    with st.popover("Clear all stops…", width="stretch"):
        st.write("Remove every stop from this route?")
        st.button("Yes, clear all", on_click=on_clear_all, type="primary")

    with st.expander("Sample addresses"):
        st.caption("In preview mode, type any of these names (or part of one). Locations are approximate.")
        for name, address, _, _ in SAMPLE_PLACES:
            st.markdown(f"- **{name}** — {address}")

# ---- Header ---------------------------------------------------------------- #
st.title("🚚 RouteWise WNY")
st.caption("Plan and run a delivery route with up to 10 stops.")

if not GEOCODER.is_live or not ROUTER.is_live:
    parts = []
    if not GEOCODER.is_live:
        parts.append("addresses are matched against a small list of **sample** Buffalo-area places (approximate locations)")
    if not ROUTER.is_live:
        parts.append("distances are **straight lines** between stops, not driving directions, and no drive times are estimated")
    st.info("**Preview mode:** " + "; ".join(parts) + ". Add an API key to use real services (see README).", icon="ℹ️")

show_messages()

# ---- Next stop card ---------------------------------------------------------- #
with st.container(border=True):
    delivered_count = sum(s.delivered for s in stops)
    if not stops:
        st.markdown("#### No stops yet")
        st.caption("Set a start and add delivery addresses below, or load the sample route from the sidebar (☰ on phones).")
    elif next_index is None:
        st.markdown("#### 🎉 All stops delivered")
    else:
        next_stop = stops[next_index]
        st.markdown(f"#### ➡️ Next: Stop {next_index + 1} — {md(next_stop.location.label)}")
        st.caption(f"{md(next_stop.address)} · {PRIORITY_BADGES[next_stop.priority]} · {next_stop.location.source_description}")
        with st.container(horizontal=True, gap="small"):
            st.link_button("🧭 Navigate to next stop", google_maps_link(next_stop.location), type="primary")
            st.button("✅ Mark delivered", on_click=on_mark_next_delivered)
        remaining = [s.location for s in stops if not s.delivered]
        links = [f"[Apple Maps]({apple_maps_link(next_stop.location)})", f"[Waze]({waze_link(next_stop.location)})"]
        if len(remaining) > 1:
            links.append(f"[All remaining stops in Google Maps]({google_maps_route_link(remaining)})")
        st.caption("Other apps: " + " · ".join(links))
    if stops:
        st.progress(delivered_count / len(stops), text=f"{delivered_count} of {len(stops)} delivered · {len(stops) - delivered_count} pending")

# ---- Route status + summary ------------------------------------------------ #
if route:
    trip = "for the current stop order" + (", including the drive back to start" if ss.route_return_to_start else "")
    road_failed = ROUTER.is_live and not route.is_road_route
    if route.is_road_route:
        st.success(f"🛣️ **Road route** from OpenRouteService {trip}. The line follows roads; distance and time "
                   "are driving estimates (no live traffic).")
    elif road_failed:
        reason = route.warnings[0] if route.warnings else "unknown error"
        st.warning(f"📏 **Approximate preview.** The road route couldn't be loaded: {md(reason)}. The map shows "
                   f"dashed straight lines {trip}. They don't follow roads, and the distance below is straight-line, "
                   "not a driving estimate.")
        wait = road_route_retry_seconds(start, stops, ss.route_return_to_start)
        with st.container(horizontal=True, gap="small", vertical_alignment="center"):
            st.button("🔄 Retry road route", on_click=retry_road_route)
            st.caption(f"Retries automatically in about {wait} s, or as soon as the route changes.")
    else:
        st.caption(f"📏 **Approximate preview:** dashed straight lines {trip}. They don't follow roads. "
                   "Add an OpenRouteService key to see the road route (see README).")

    first_pending_leg = next_index if next_index is not None else len(route.legs)
    remaining_legs = route.legs[first_pending_leg:]
    remaining_m = sum(leg.distance_m for leg in remaining_legs)
    with st.container(horizontal=True, gap="medium"):
        if route.is_road_route:
            st.metric("Total distance", format_miles(route.total_distance_m), help="Road distance from OpenRouteService.")
            st.metric("Driving time", format_duration(route.total_duration_s), help="Estimated by OpenRouteService; excludes time spent at stops and live traffic.")
            remaining_s = sum(leg.duration_s for leg in remaining_legs)
            st.metric("Remaining", f"{format_miles(remaining_m)} · {format_duration(remaining_s)}")
        else:
            st.metric("Straight-line distance", f"≈ {format_miles(route.total_distance_m)}", help="As the crow flies. Real driving distance is longer.")
            st.metric("Remaining (straight line)", f"≈ {format_miles(remaining_m)}")
            st.metric("Driving time", "—", help="Road route unavailable right now." if road_failed
                      else "Needs a routing service. See README.")

# ---- Map and stops --------------------------------------------------------- #
map_col, list_col = st.columns([1, 1], gap="large")

with map_col:
    st.subheader("Map")
    fmap = build_map(start, stops, route, next_index)
    # The map HTML is built by us; all text from users or lookup services is escaped in map_view.py.
    st.iframe(fmap.get_root().render(), height=460)
    line_note = ("solid line = road route" if route and route.is_road_route
                 else "dashed line = approximate preview (straight lines, not roads)")
    st.caption(f"S = start · 🔵 Normal · 🟠 High · 🔴 Urgent · ⚪ ✓ delivered · yellow ring = next stop · {line_note}")

with list_col:
    # Start location
    st.subheader("Start")
    if start:
        st.markdown(f"📍 **{md(start.label)}**")
        st.caption(f"{md(start.address)} · {start.source_description}")
    with st.form("start_form", border=False):
        st.text_input(
            "Starting location",
            key="start_input",
            placeholder="Restaurant address, place name, or lat, lon",
            label_visibility="collapsed" if start else "visible",
        )
        st.form_submit_button("Change start" if start else "Set start", on_click=on_set_start)

    # Route tools
    st.subheader(f"Stops ({len(stops)}/{MAX_STOPS})")
    with st.container(horizontal=True, gap="small"):
        st.button("✨ Optimize route", on_click=on_optimize, type="primary", disabled=len(stops) < 2,
                  help="Urgent first, then High, then Normal, then the lowest-cost order within those rules. Checks every allowed order when there are few enough; otherwise uses a fast heuristic that isn't guaranteed to be the shortest. Locked and delivered stops stay put.")
        st.button("Reset priorities", on_click=on_reset_priorities, disabled=not stops)
        st.button("Restore entry order", on_click=on_restore_entry_order, disabled=not stops,
                  help="Put stops back in the order you added them (ignores locks).")
    ss.return_to_start_toggle = ss.route_return_to_start  # widget mirrors the shared setting
    st.toggle("Return to start at the end", key="return_to_start_toggle", on_change=on_return_toggle)

    # One card per stop
    for index, stop in enumerate(stops):
        # Keep widgets in sync with the stop data (the stop is the source of truth).
        ss[f"priority_{stop.id}"] = stop.priority
        ss[f"lock_{stop.id}"] = stop.locked
        ss[f"delivered_{stop.id}"] = stop.delivered
        ss.setdefault(f"edit_{stop.id}", stop.address)

        with st.container(border=True):
            if stop.delivered:
                status = "✅ Delivered"
            elif index == next_index:
                status = "➡️ **Next**"
            else:
                status = "⏳ Pending"
            lock = " · 🔒 Locked" if stop.locked else ""
            st.markdown(f"**{index + 1}. {md(stop.location.label)}**  \n{status} · {PRIORITY_BADGES[stop.priority]}{lock}")

            details = [md(stop.address), stop.location.source_description]
            if route and index < len(route.legs):
                leg = route.legs[index]
                if route.is_road_route:
                    details.append(f"{format_miles(leg.distance_m)} · {format_duration(leg.duration_s)} from previous")
                else:
                    details.append(f"≈ {format_miles(leg.distance_m)} straight-line from previous")
            st.caption(" · ".join(details))

            with st.container(horizontal=True, gap="small", vertical_alignment="center"):
                st.button("⬆️", key=f"up_{stop.id}", on_click=on_move, args=(stop.id, -1),
                          disabled=stop_ops.move_target(stops, index, -1) is None, help="Move up")
                st.button("⬇️", key=f"down_{stop.id}", on_click=on_move, args=(stop.id, 1),
                          disabled=stop_ops.move_target(stops, index, 1) is None, help="Move down")
                st.checkbox("Delivered", key=f"delivered_{stop.id}", on_change=on_delivered_change, args=(stop.id,))
                st.checkbox("🔒 Lock", key=f"lock_{stop.id}", on_change=on_lock_change, args=(stop.id,),
                            help="Keep this stop in its position when optimizing. Locked stops can't be moved with the arrows.")
            st.segmented_control("Priority", PRIORITIES, key=f"priority_{stop.id}", on_change=on_priority_change,
                                 args=(stop.id,), label_visibility="collapsed")

            with st.expander("Edit or remove"):
                with st.form(f"edit_form_{stop.id}", border=False):
                    st.text_input("Address", key=f"edit_{stop.id}")
                    with st.container(horizontal=True, gap="small"):
                        st.form_submit_button("Save address", on_click=on_edit_stop, args=(stop.id,))
                        st.form_submit_button("🗑️ Remove stop", on_click=on_remove_stop, args=(stop.id,))

    # Add a stop
    if len(stops) < MAX_STOPS:
        with st.form("add_form", border=True):
            st.text_input("Add a delivery address", key="new_stop_input",
                          placeholder="e.g. 999 Broadway, Buffalo, NY  ·  or  42.89, -78.84")
            st.form_submit_button("➕ Add stop", on_click=on_add_stop, type="primary")
    else:
        st.info(f"Maximum of {MAX_STOPS} stops reached. Remove one to add another.")
