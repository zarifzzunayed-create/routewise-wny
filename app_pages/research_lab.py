"""Research Lab page: compare route-ordering algorithms side by side.

Safety rule: running a comparison NEVER changes the driver's active route.
Comparisons work on a copy. Only the explicit "Apply" button changes the route,
and only if the route hasn't changed since the comparison was run.

The algorithms and measurements live in routewise/research/ (no Streamlit there).
"""
from __future__ import annotations

import copy
import html

import streamlit as st

from routewise.formatting import format_duration, format_miles
from routewise.map_view import build_map
from routewise.models import Location, Stop
from routewise.reachability import describe_unreachable
from routewise.research.compare import build_problem, run_comparison
from routewise.research.scenarios import SAMPLE_SCENARIO_NAME, sample_scenario
from routewise.routing import RoutingError
from routewise.ui import components as ui
from routewise.ui_services import (
    STRAIGHT_LINE,
    get_route,
    get_services,
    md,
    notify,
    road_distance_duration_matrix,
    route_points,
)

_, ROUTER, _ = get_services()
ss = st.session_state
route = get_route()
ss.setdefault("lab", None)  # last comparison (dict), kept when switching pages
ss.setdefault("lab_undo", None)  # stop ids in the order before the last Apply

SAMPLE, CURRENT = "Sample scenario", "My current route"
# Theme-colored dots (Streamlit color names follow light/dark mode); the legend names them.
PRIORITY_ICONS = {"Urgent": ":red[●]", "High": ":orange[●]", "Normal": ":gray[●]"}


# =========================================================================== #
# Helpers
# =========================================================================== #
def route_signature(start: Location | None, stops: list[Stop]) -> tuple:
    """Everything about the active route that a comparison depends on."""
    return (
        start.coords if start else None,
        tuple((s.id, s.location.coords, s.priority, s.locked, s.delivered) for s in stops),
    )


def travel_data(start: Location, stops: list[Stop]):
    """Distance matrix (+ durations if real road data is available) shared by every approach."""
    points = route_points(start, stops, return_to_start=False)
    if ROUTER.is_live:
        try:
            distance, duration = road_distance_duration_matrix(points, ROUTER)
            names = ["Start"] + [f"Stop {i + 1} ({s.location.label})" for i, s in enumerate(stops)]
            gaps = describe_unreachable(distance, names)
            notes = [f"{gaps} Orders that use those connections are marked not drivable and get no distance or time."] if gaps else []
            return distance, duration, True, notes
        except RoutingError as error:
            warning = f"Road data unavailable ({error}). Using straight-line distances instead."
            return STRAIGHT_LINE.matrix(list(points)), None, False, [warning]
    return STRAIGHT_LINE.matrix(list(points)), None, False, []


def fixed_counts(stops: list[Stop]) -> tuple[int, int]:
    return sum(s.locked for s in stops), sum(s.delivered for s in stops)


def format_ms(ms: float) -> str:
    if ms < 0.01:
        return "< 0.01 ms"
    return f"{ms:.2f} ms" if ms < 10 else f"{ms:,.0f} ms"


def sequence_text(order: list[int], stops: list[Stop], missing_legs, return_to_start: bool) -> str:
    """S → 1. stop → 2. stop ..., with ⛔ on any leg that has no road connection."""
    missing = set(missing_legs)
    text, previous_point = "**S**", 0
    for position, index in enumerate(order, start=1):
        stop = stops[index]
        arrow = " ⛔→ " if (previous_point, index + 1) in missing else " → "
        marks = (" 🔒" if stop.locked else "") + (" ✓" if stop.delivered else "")
        text += f"{arrow}**{position}.** {PRIORITY_ICONS[stop.priority]} {md(stop.location.label)}{marks}"
        previous_point = index + 1
    if return_to_start and order:
        text += (" ⛔→ " if (previous_point, 0) in missing else " → ") + "**S**"
    return text


def distance_text(result, prefix: str) -> str:
    if result.failed:
        return "no drivable order found"
    if not result.drivable:
        count = len(result.missing_legs)
        return f"not drivable ({count} leg{'s' if count != 1 else ''} with no road)"
    return prefix + format_miles(result.distance_m)


def vs_shortest_text(result, shortest: float | None) -> str:
    if result.extra_vs_shortest_m is None:
        return "—"
    if result.extra_vs_shortest_m < 1:
        return "shortest"
    percent = f" (+{result.extra_vs_shortest_m / shortest:.0%})" if shortest else ""
    return f"+{format_miles(result.extra_vs_shortest_m)}{percent}"


def driving_time_text(result) -> str:
    if not result.drivable:
        return "— (not drivable)"
    if result.duration_s is None:
        return "— (needs road data)"
    return format_duration(result.duration_s)


# =========================================================================== #
# Callbacks
# =========================================================================== #
def remember(key: str):
    ss.lab_choices[key] = ss[key]


def remember_source():
    if ss.lab_source in (SAMPLE, CURRENT):  # None when the selected option is clicked again
        ss.lab_choices["lab_source"] = ss.lab_source


def on_run():
    source = ss.lab_choices["lab_source"]
    if source == SAMPLE:
        start, stops = sample_scenario()
    else:
        start, stops = route.start, copy.deepcopy(route.stops)  # a copy: the comparison can't touch the real route
    distance, duration, is_road, warnings = travel_data(start, stops)
    problem = build_problem(stops, distance, ss.lab_respect_fixed, ss.lab_return)
    delivered = {i for i, s in enumerate(stops) if s.delivered}
    results = run_comparison(problem, duration, delivered, include_current=source == CURRENT)
    ss.lab = {
        "source": source,
        "respect_fixed": ss.lab_respect_fixed,
        "return_to_start": ss.lab_return,
        "start": start,
        "stops": stops,
        "results": results,
        "is_road": is_road,
        "warnings": warnings,
        "fixed_count": len(problem.fixed_positions),
        "had_fixed": any(fixed_counts(stops)),
        "signature": route_signature(route.start, route.stops) if source == CURRENT else None,
        "applied": None,
    }


def on_apply(approach_key: str):
    lab = ss.lab
    if lab is None or lab["signature"] != route_signature(route.start, route.stops):
        notify("warning", "Route changed", "Your route changed since this comparison was run. Run it again before applying.")
        return
    result = next(r for r in lab["results"] if r.approach.key == approach_key)
    if not result.drivable:
        notify("warning", "Not applied", f"“{result.approach.name}” uses a connection with no road route.")
        return
    ss.lab_undo = route.order_ids()
    route.restore_order([lab["stops"][i].id for i in result.order])
    lab["signature"] = None  # orders refer to the old positions; a new run is needed to apply another
    lab["applied"] = result.approach.name
    notify("success", "Order applied", f"“{result.approach.name}” is now your active route. Open Route planner to see it.")


def on_undo():
    previous = ss.lab_undo
    if previous and route.restore_order(previous):
        notify("info", "Apply undone", "Your route is back in the order it had before Apply.")
    else:
        notify("warning", "Can't undo", "Stops were added or removed since Apply.")
    ss.lab_undo = None
    if ss.lab:
        ss.lab["signature"] = None


# =========================================================================== #
# Layout
# =========================================================================== #
# Streamlit forgets widget values when you switch pages, so the Lab's choices are kept in
# a plain dict and copied into the widgets on every run.
ss.setdefault("lab_choices", {"lab_source": SAMPLE, "lab_respect_fixed": True, "lab_return": route.return_to_start})
for key, value in ss.lab_choices.items():
    ss[key] = value

ui.page_header("Research Lab", "Compare ordering algorithms")
ui.show_notices(allow_undo=False)
st.caption("Comparing never changes your active route. Only an **Apply** button does.")

# ---- Settings -------------------------------------------------------------- #
has_route = route.start is not None and len(route.stops) >= 2
source = ss.lab_choices["lab_source"]
with st.container(key="rwcard_lab_settings"):
    ui.section_title("What to compare")
    st.segmented_control("Route to compare", [SAMPLE, CURRENT], key="lab_source", on_change=remember_source,
                         label_visibility="collapsed")
    if source == SAMPLE:
        st.caption(f"**{SAMPLE_SCENARIO_NAME}.** Buffalo landmarks with approximate locations; works without an API key.")
        with st.expander("Scenario stops (in entry order)"):
            _, sample_stops = sample_scenario()
            for s in sample_stops:
                st.markdown(f"{s.entry_number}. {PRIORITY_ICONS[s.priority]} {s.priority} · {md(s.location.label)}")
    elif not has_route:
        st.info("Your route needs a start and at least 2 stops. Set them up on the Route planner page.",
                icon=":material/info:")
    else:
        locked, delivered = fixed_counts(route.stops)
        st.caption(f"Your route: {len(route.stops)} stops · {locked} locked · {delivered} delivered. "
                   "It will be copied, not changed.")
    st.toggle("Keep locked and delivered stops in place (every approach)", key="lab_respect_fixed",
              on_change=remember, args=("lab_respect_fixed",))
    st.toggle("Include the drive back to start", key="lab_return", on_change=remember, args=("lab_return",))
    if source == CURRENT and has_route and any(fixed_counts(route.stops)):
        if ss.lab_respect_fixed:
            st.caption("Locked and delivered stops keep their positions in every approach; delivered stops "
                       "don't count toward priority violations.")
        else:
            st.warning("Locked and delivered stops will move like any other stop. This is a pure algorithm "
                       "comparison; its results can't be applied to your route.", icon=":material/warning:")
    st.button("Run comparison", type="primary", icon=":material/play_arrow:", on_click=on_run,
              disabled=source == CURRENT and not has_route)

if ss.lab_undo:
    with st.container(key="rwcard_lab_undo", horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown("You applied a comparison result to your route.", width="stretch")
        st.button("Undo last Apply", icon=":material/undo:", on_click=on_undo)

# ---- Results --------------------------------------------------------------- #
lab = ss.lab
if lab is None:
    st.stop()

current_settings = (source, ss.lab_respect_fixed, ss.lab_return)
if current_settings != (lab["source"], lab["respect_fixed"], lab["return_to_start"]):
    st.info("Settings changed since these results were calculated. Press **Run comparison** to update them.",
            icon=":material/refresh:")
elif lab["source"] == CURRENT and lab["signature"] is not None and lab["signature"] != route_signature(route.start, route.stops):
    st.info("Your route changed since these results were calculated. Press **Run comparison** to update them.",
            icon=":material/refresh:")

st.subheader(f"Results: {'sample scenario' if lab['source'] == SAMPLE else 'your current route'}")
if lab["applied"]:
    st.caption(f"Calculated before you applied “{md(lab['applied'])}”. “Your current order” means the order at that time.")
for warning in lab["warnings"]:
    st.warning(md(warning), icon=":material/warning:")
if lab["is_road"]:
    st.markdown(":green-badge[:material/route: Road data] Distances and driving times from OpenRouteService (no live traffic).")
else:
    st.markdown(":gray-badge[:material/straighten: Approximate] Straight-line distances, not driving distances; "
                "no driving time without road data.")

prefix = "" if lab["is_road"] else "≈ "
results = lab["results"]
by_key = {r.approach.key: r for r in results}
drivable = [r for r in results if r.distance_m is not None]
shortest = min((r.distance_m for r in drivable), default=None)

# Summary: the numbers most people look for first.
with st.container(key="rwcard_lab_summary"):
    with st.container(horizontal=True, gap="small"):
        best = min(drivable, key=lambda r: r.distance_m) if drivable else None
        st.metric("Shortest drivable", f"{prefix}{format_miles(best.distance_m)}" if best else "none",
                  help=best.approach.name if best else "No approach found a drivable order.")
        priority = by_key.get("priority")
        st.metric("Priority-aware", distance_text(priority, prefix),
                  delta=(vs_shortest_text(priority, shortest) if priority and priority.drivable
                         and priority.extra_vs_shortest_m and priority.extra_vs_shortest_m >= 1 else None),
                  delta_color="off", help="RouteWise's optimizer: Urgent → High → Normal, then the lowest distance.")
        exact = by_key.get("exact")
        st.metric("Exact route: priority violations", exact.violations if exact else "—",
                  help="The exact shortest route ignores priorities, so it may deliver Normal stops before Urgent ones.")
        undrivable = sum(not r.drivable for r in results)
        if undrivable:
            st.metric("Not drivable", f"{undrivable} of {len(results)}",
                      help="Orders that use a connection with no road route.")
    if best:
        st.caption(f"Shortest: {best.approach.name}.")
if not drivable:
    st.error("None of these orders can be driven: each one needs a connection that has no road route. "
             "Check the addresses listed above, or remove the stop that can't be reached.", icon=":material/error:")

distance_label = "Road distance" if lab["is_road"] else "Straight-line distance (≈)"
with st.container(key="lab_table"):
    st.dataframe(
        [{
            "Approach": r.approach.name,
            distance_label: distance_text(r, prefix),
            "vs. shortest": vs_shortest_text(r, shortest),
            "Driving time": driving_time_text(r),
            "Priority violations": r.violations,
            "Method": r.method,
            "Calc time": format_ms(r.calc_ms),
        } for r in results],
        hide_index=True,
        width="stretch",
    )

with st.expander("How to read these results", icon=":material/help:"):
    st.markdown(
        "- **Priority violations:** pairs where a lower-priority stop comes before a higher-priority one "
        "(Normal before High/Urgent, or High before Urgent). Delivered stops don't count.\n"
        "- **Method:** how each order was found. Only *exhaustive* and *exact* methods guarantee the lowest cost for "
        "what they optimize; *heuristic* and *greedy* results may not be the shortest.\n"
        "- **Not drivable:** the order uses a connection with no road route, so no distance or time is shown, "
        "and it can't be applied.\n"
        "- **Calc time:** fastest of 3 runs on this computer, excluding the time to fetch distance data."
        + ("\n- Every total includes the drive back to start." if lab["return_to_start"] else "")
    )
with st.expander("About the approaches", icon=":material/menu_book:"):
    st.markdown(
        "- **Original entry order:** stops in the order they were typed. A baseline.\n"
        "- **Nearest next stop:** always drive to the closest unvisited stop. Fast, can leave a far stop for last. "
        "Ignores priorities.\n"
        "- **RouteWise priority-aware:** Urgent first, then High, then Normal; the lowest distance within those rules "
        "(every allowed order for smaller cases, a heuristic for larger ones).\n"
        "- **Exact shortest distance:** Held-Karp dynamic programming finds the provably shortest drivable order. "
        "Ignores priorities."
    )

# Can these results be applied to the driver's route?
if lab["source"] == SAMPLE:
    apply_block = "Sample-scenario results can't be applied to your route."
elif not lab["respect_fixed"] and lab["had_fixed"]:
    apply_block = ("This comparison moved locked/delivered stops, so it can't be applied. Turn on “Keep locked and "
                   "delivered stops in place” and run again.")
elif lab["applied"]:
    apply_block = f"You applied “{lab['applied']}”. Run the comparison again to apply a different order."
elif lab["signature"] != route_signature(route.start, route.stops):
    apply_block = "Your route changed since this comparison. Run it again to apply an order."
else:
    apply_block = None

st.subheader("Approaches")
if apply_block:
    st.caption(apply_block)
for r in results:
    with st.container(key=f"rwcard_result_{r.approach.key}"):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.markdown(f'<p class="rw-section-title">{html.escape(r.approach.name)}</p>', unsafe_allow_html=True,
                        width="stretch")
            if r.approach.key != "current":
                st.markdown(":green-badge[Honors priorities]" if r.approach.honors_priorities
                            else ":gray-badge[Ignores priorities]")
            if not r.drivable:
                st.markdown(":red-badge[:material/block: Not drivable]")
        facts = [f"**{distance_text(r, prefix)}**", f"vs. shortest: {vs_shortest_text(r, shortest)}"]
        if lab["is_road"]:
            facts.append(f"driving: {driving_time_text(r)}")
        facts += [f"{r.violations} priority violation{'s' if r.violations != 1 else ''}", f"calc {format_ms(r.calc_ms)}"]
        st.markdown(" · ".join(facts))
        st.caption(f"{r.approach.summary} Method: {r.method}.")
        if r.failed:
            st.caption("No order meets this approach's rules without a missing road. Current order shown for reference:")
        st.markdown(sequence_text(r.order, lab["stops"], r.missing_legs, lab["return_to_start"]))
        if r.approach.key != "current":
            blocked = apply_block or (None if r.drivable else "This order uses a connection with no road route, so it can't be applied.")
            st.button("Apply this order to my route", key=f"apply_{r.approach.key}", on_click=on_apply,
                      args=(r.approach.key,), disabled=blocked is not None, help=blocked)
st.caption("S = start · :red[●] Urgent · :orange[●] High · :gray[●] Normal · 🔒 locked · ✓ delivered · ⛔→ leg with no road connection")

# ---- Map preview ----------------------------------------------------------- #
st.subheader("Map preview")
names = [r.approach.name for r in results]
choice = st.selectbox("Approach to show", names, index=len(names) - 1)
picked = results[names.index(choice)]
ordered = [lab["stops"][i] for i in picked.order]
points = [lab["start"].coords] + [s.location.coords for s in ordered]
if lab["return_to_start"]:
    points.append(lab["start"].coords)
preview = STRAIGHT_LINE.route(points)
st.iframe(build_map(lab["start"], ordered, preview, next_index=None).get_root().render(), height=440)
st.caption("Approximate preview: dashed straight lines connect the stops in order; they are not a road path."
           + ("" if picked.drivable else " This order includes a leg with no road connection."))
