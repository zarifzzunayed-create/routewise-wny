"""Research Lab page: compare route-ordering algorithms side by side.

Safety rule: running a comparison NEVER changes the driver's active route.
Comparisons work on a copy. Only the explicit "Apply" button changes the route,
and only if the route hasn't changed since the comparison was run.

The algorithms and measurements live in routewise/research/ (no Streamlit there).
"""
from __future__ import annotations

import copy

import streamlit as st

from routewise.formatting import format_duration, format_miles
from routewise.map_view import build_map
from routewise.models import Location, Stop
from routewise.reachability import describe_unreachable
from routewise.research.compare import build_problem, run_comparison
from routewise.research.scenarios import SAMPLE_SCENARIO_NAME, sample_scenario
from routewise.routing import RoutingError
from routewise.ui_services import (
    STRAIGHT_LINE,
    flash,
    get_services,
    md,
    mobile_css,
    road_distance_duration_matrix,
    route_points,
    show_messages,
)

_, ROUTER, _ = get_services()
ss = st.session_state
ss.setdefault("lab", None)  # last comparison (dict), kept when switching pages
ss.setdefault("lab_undo", None)  # stop ids in the order before the last Apply

SAMPLE, CURRENT = "Built-in WNY sample scenario", "My current route"
PRIORITY_ICONS = {"Urgent": "🔴", "High": "🟠", "Normal": "🔵"}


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
            names = ["Start"] + [f"Stop {i + 1} ({md(s.location.label)})" for i, s in enumerate(stops)]
            gaps = describe_unreachable(distance, names)
            notes = [f"{gaps} Orders that use those connections are marked **not drivable** and get no distance or time."] if gaps else []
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


# =========================================================================== #
# Callbacks
# =========================================================================== #
def remember(key: str):
    ss.lab_choices[key] = ss[key]


def on_run():
    if ss.lab_source == SAMPLE:
        start, stops = sample_scenario()
    else:
        start, stops = ss.start, copy.deepcopy(ss.stops)  # a copy: the comparison can't touch the real route
    distance, duration, is_road, warnings = travel_data(start, stops)
    problem = build_problem(stops, distance, ss.lab_respect_fixed, ss.lab_return)
    delivered = {i for i, s in enumerate(stops) if s.delivered}
    results = run_comparison(problem, duration, delivered, include_current=ss.lab_source == CURRENT)
    ss.lab = {
        "source": ss.lab_source,
        "respect_fixed": ss.lab_respect_fixed,
        "return_to_start": ss.lab_return,
        "start": start,
        "stops": stops,
        "results": results,
        "is_road": is_road,
        "warnings": warnings,
        "fixed_count": len(problem.fixed_positions),
        "had_fixed": any(fixed_counts(stops)),
        "signature": route_signature(ss.start, ss.stops) if ss.lab_source == CURRENT else None,
        "applied": None,
    }


def on_apply(approach_key: str):
    lab = ss.lab
    if lab is None or lab["signature"] != route_signature(ss.start, ss.stops):
        flash("warning", "Your route changed since this comparison was run. Run the comparison again before applying.")
        return
    result = next(r for r in lab["results"] if r.approach.key == approach_key)
    if not result.drivable:
        flash("warning", f"“{result.approach.name}” uses a connection with no road route, so it wasn't applied.")
        return
    live_by_id = {s.id: s for s in ss.stops}
    ss.lab_undo = [s.id for s in ss.stops]
    ss.stops = [live_by_id[lab["stops"][i].id] for i in result.order]
    lab["signature"] = None  # orders refer to the old positions; a new run is needed to apply another
    lab["applied"] = result.approach.name
    flash("success", f"Applied “{result.approach.name}” to your active route. Open Route Planner to see it.")


def on_undo():
    previous = ss.lab_undo
    if previous and sorted(previous) == sorted(s.id for s in ss.stops):
        by_id = {s.id: s for s in ss.stops}
        ss.stops = [by_id[i] for i in previous]
        flash("info", "Your route is back in the order it had before Apply.")
    else:
        flash("warning", "Can't undo: stops were added or removed since Apply.")
    ss.lab_undo = None
    if ss.lab:
        ss.lab["signature"] = None


# =========================================================================== #
# Layout
# =========================================================================== #
mobile_css()
# Streamlit forgets widget values when you switch pages, so the Lab's choices are kept in
# a plain dict and copied into the widgets on every run.
ss.setdefault("lab_choices", {"lab_source": SAMPLE, "lab_respect_fixed": True, "lab_return": ss.route_return_to_start})
for key, value in ss.lab_choices.items():
    ss[key] = value

st.title("🧪 Research Lab")
st.caption(
    "Compare route algorithms on the same start, stops and distance data. "
    "Comparing never changes your active route; only an **Apply** button does."
)
show_messages()

# ---- Inputs ---------------------------------------------------------------- #
has_route = ss.start is not None and len(ss.stops) >= 2
with st.container(border=True):
    st.radio("Route to compare", [SAMPLE, CURRENT], key="lab_source", horizontal=True,
             on_change=remember, args=("lab_source",))
    st.toggle("Keep locked and delivered stops in place (in every approach)", key="lab_respect_fixed",
              on_change=remember, args=("lab_respect_fixed",))
    st.toggle("Include the drive back to start", key="lab_return", on_change=remember, args=("lab_return",))

    if ss.lab_source == SAMPLE:
        st.caption(f"**{SAMPLE_SCENARIO_NAME}.** Sample data: Buffalo landmarks with approximate locations; works without an API key.")
        with st.expander("Scenario stops (in entry order)"):
            _, sample_stops = sample_scenario()
            for s in sample_stops:
                st.markdown(f"{s.entry_number}. {PRIORITY_ICONS[s.priority]} {s.priority} — {s.location.label}")
    elif not has_route:
        st.info("Your current route needs a start and at least 2 stops. Set them up on the Route Planner page.")
    else:
        locked, delivered = fixed_counts(ss.stops)
        st.caption(f"Your route: {len(ss.stops)} stops · {locked} locked · {delivered} delivered. It will be copied, not changed.")
        if locked or delivered:
            if ss.lab_respect_fixed:
                st.caption("Locked and delivered stops keep their current positions in **every** approach, so each "
                           "approach only reorders the other stops. Delivered stops don't count toward priority violations.")
            else:
                st.warning("Locked and delivered stops will be moved like any other stop. This is a pure algorithm "
                           "comparison; its results can't be applied to your route.")

    st.button("▶ Run comparison", type="primary", on_click=on_run, disabled=ss.lab_source == CURRENT and not has_route)

if ss.lab_undo:
    st.button("↩️ Undo last Apply", on_click=on_undo)

# ---- Results --------------------------------------------------------------- #
lab = ss.lab
if lab is None:
    st.stop()

current_settings = (ss.lab_source, ss.lab_respect_fixed, ss.lab_return)
if current_settings != (lab["source"], lab["respect_fixed"], lab["return_to_start"]):
    st.info("Settings changed since these results were calculated. Press **Run comparison** to update them.")
elif lab["source"] == CURRENT and lab["signature"] is not None and lab["signature"] != route_signature(ss.start, ss.stops):
    st.info("Your route changed since these results were calculated. Press **Run comparison** to update them.")

st.subheader(f"Results: {'sample scenario' if lab['source'] == SAMPLE else 'your current route'}")
for warning in lab["warnings"]:
    st.warning(warning)
if lab["is_road"]:
    st.success("Distances and driving times are road estimates from OpenRouteService (no live traffic).")
else:
    st.warning("**Approximate distances:** straight lines between stops (as the crow flies), not driving distances. "
               "Driving time isn't shown because no road-routing data is available.")
st.info("**Exact shortest distance optimizes distance only.** It may visit Normal stops before Urgent ones, "
        "so check its priority violations before using it.", icon="⚠️")

distance_label = "Road distance" if lab["is_road"] else "Straight-line distance (≈)"
prefix = "" if lab["is_road"] else "≈ "
results = lab["results"]
drivable_distances = [r.distance_m for r in results if r.distance_m is not None]
shortest = min(drivable_distances) if drivable_distances else None
rows = []
for r in results:
    if r.extra_vs_shortest_m is None:
        extra = "—"
    elif r.extra_vs_shortest_m < 1:
        extra = "shortest"
    else:
        percent = f" (+{r.extra_vs_shortest_m / shortest:.0%})" if shortest else ""
        extra = f"+{format_miles(r.extra_vs_shortest_m)}{percent}"
    if not r.drivable:
        driving_time = "— (not drivable)"
    elif r.duration_s is None:
        driving_time = "— (needs road data)"
    else:
        driving_time = format_duration(r.duration_s)
    rows.append({
        "Approach": r.approach.name,
        distance_label: distance_text(r, prefix),
        "vs. shortest": extra,
        "Driving time": driving_time,
        "Priority violations": r.violations,
        "Method": r.method,
        "Calc time": format_ms(r.calc_ms),
    })
st.dataframe(rows, hide_index=True, width="stretch")
if not drivable_distances:
    st.error("None of these orders can be driven: each one needs a connection that has no road route. "
             "Check the addresses listed above, or remove the stop that can't be reached.")
st.caption(
    "**Priority violations** = pairs where a lower-priority stop comes before a higher-priority one (Normal before "
    "High/Urgent, or High before Urgent); delivered stops are not counted. **Method** says how each order was found: "
    "only *exhaustive* and *exact* methods guarantee the lowest cost for what they optimize; a *heuristic* or *greedy* "
    "result may not be the shortest. **Not drivable** = the order uses a connection with no road route, so no "
    "distance or time is shown. **Calc time** = fastest of 3 runs on this computer, excluding the time to fetch distance data."
    + (" Includes the drive back to start." if lab["return_to_start"] else "")
)

# Can these results be applied to the driver's route?
if lab["source"] == SAMPLE:
    apply_block = "These are sample-scenario results; they can't be applied to your route."
elif not lab["respect_fixed"] and lab["had_fixed"]:
    apply_block = "This comparison moved locked/delivered stops, so it can't be applied. Turn on “Keep locked and delivered stops in place” and run again."
elif lab["applied"]:
    apply_block = f"You applied “{lab['applied']}”. Run the comparison again to apply a different order."
elif lab["signature"] != route_signature(ss.start, ss.stops):
    apply_block = "Your route changed since this comparison. Run it again to apply an order."
else:
    apply_block = None

st.subheader("Stop sequences")
st.caption("S = start · 🔴 Urgent · 🟠 High · 🔵 Normal · 🔒 locked · ✓ delivered · ⛔→ leg with no road connection")
for r in results:
    with st.container(border=True):
        honors = " · honors priorities" if r.approach.honors_priorities else ""
        st.markdown(f"**{r.approach.name}** — {distance_text(r, prefix)} · "
                    f"{r.violations} priority violation{'s' if r.violations != 1 else ''}{honors}")
        st.caption(f"{r.approach.summary} Method: {r.method}.")
        if r.failed:
            st.caption("No order meets this approach's rules without a missing road, so no sequence is proposed. "
                       "Showing the current order for reference:")
        st.markdown(sequence_text(r.order, lab["stops"], r.missing_legs, lab["return_to_start"]))
        if r.approach.key != "current":
            blocked = apply_block or (None if r.drivable else "This order uses a connection with no road route, so it can't be applied.")
            st.button("Apply this order to my route", key=f"apply_{r.approach.key}", on_click=on_apply,
                      args=(r.approach.key,), disabled=blocked is not None, help=blocked)
if apply_block:
    st.caption(apply_block)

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
st.iframe(build_map(lab["start"], ordered, preview, next_index=None).get_root().render(), height=420)
st.caption("Approximate preview: dashed straight lines connect the stops in order; they are not a road path."
           + ("" if picked.drivable else " This order includes a leg with no road connection."))
