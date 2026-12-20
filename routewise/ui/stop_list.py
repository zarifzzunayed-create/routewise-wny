"""The stop list: compact rows, one edit panel at a time, and delivery-mode rows.

Every widget key includes the stop's stable id, so editing, reordering or
removing one stop never resets another stop's controls. The RouteSession is
the source of truth: widget values are copied from it before drawing and
written back by the callbacks.
"""
from __future__ import annotations

import streamlit as st

from ..delivery import leg_into
from ..geocoding import GeocodingError
from ..models import PRIORITIES, Location, Stop
from ..route_session import RouteSession
from ..routing import RouteResult
from ..ui_services import get_route, get_services, lookup_address, md, notify, offer_undo
from . import components as ui

LOCK_HELP = ("Optimize keeps a locked stop at its position. The move buttons can't move it, "
             "and other stops hop over it.")


# --------------------------------------------------------------------------- #
# Callbacks
# --------------------------------------------------------------------------- #
def find_location(text: str) -> Location | None:
    geocoder, _, _ = get_services()
    try:
        return lookup_address(text, geocoder, geocoder.name)
    except GeocodingError as error:
        notify("error", "Check this address", str(error))
        return None


def on_edit(stop_id: str) -> None:
    stop = get_route().get(stop_id)
    if stop:
        st.session_state.editing_stop = stop_id
        st.session_state[f"edit_{stop_id}"] = stop.address  # start the address box from the saved value


def on_done_editing() -> None:
    st.session_state.editing_stop = None


def on_save_address(stop_id: str) -> None:
    route = get_route()
    index = route.find(stop_id)
    location = find_location(st.session_state[f"edit_{stop_id}"])
    if index is not None and location:
        route.update_location(stop_id, location)
        st.session_state[f"edit_{stop_id}"] = location.address
        notify("success", "Address updated", f"Stop {index + 1}: {location.label} · {location.source_description}.")


def on_remove(stop_id: str) -> None:
    removed = get_route().remove_stop(stop_id)
    st.session_state.editing_stop = None
    if removed:
        offer_undo(f"Removed {removed.stop.location.label}.", "remove", removed)


def on_move(stop_id: str, direction: int) -> None:
    get_route().move(stop_id, direction)


def on_priority(stop_id: str) -> None:
    value = st.session_state[f"priority_{stop_id}"]
    if value in PRIORITIES:  # None = the selected option was clicked again
        get_route().set_priority(stop_id, value)


def on_lock(stop_id: str) -> None:
    get_route().set_locked(stop_id, st.session_state[f"lock_{stop_id}"])


def on_delivered_toggle(stop_id: str) -> None:
    get_route().set_delivered(stop_id, st.session_state[f"delivered_{stop_id}"])


def on_mark_delivered(stop_id: str) -> None:
    route = get_route()
    index = route.find(stop_id)
    if index is None:
        return
    route.set_delivered(stop_id, True)
    offer_undo(f"Stop {index + 1} delivered: {route.stops[index].location.label}.", "delivered", stop_id)


def on_mark_pending(stop_id: str) -> None:
    route = get_route()
    route.set_delivered(stop_id, False)
    index = route.find(stop_id)
    notify("info", "Marked pending", f"Stop {index + 1} is back on the list." if index is not None else None)


# --------------------------------------------------------------------------- #
# Rows
# --------------------------------------------------------------------------- #
def _meta(route: RouteSession, result: RouteResult | None, index: int, stop: Stop) -> str:
    parts = []
    if stop.address and stop.address != stop.location.label:
        parts.append(stop.address)
    origin = "the start" if index == 0 else "previous stop"
    leg = ui.leg_text(leg_into(route, result, index), bool(result and result.is_road_route), origin)
    if leg:
        parts.append(leg)
    return " · ".join(parts) if parts else stop.location.source_description


def _row_state(stop: Stop, is_next: bool, editing: bool = False) -> str:
    return "edit" if editing else "done" if stop.delivered else "next" if is_next else "todo"


def planning_rows(route: RouteSession, result: RouteResult | None) -> None:
    """Compact rows with an Edit button; the stop being edited opens its panel in place."""
    next_index = route.next_index if route.delivered_count else None  # "Next" only matters once deliveries began
    editing = st.session_state.editing_stop
    for index, stop in enumerate(route.stops):
        is_editing = editing == stop.id
        with st.container(key=f"rwstop_{_row_state(stop, index == next_index, is_editing)}_{stop.id}"):
            with st.container(horizontal=True, vertical_alignment="top", gap="small", wrap=False):
                ui.stop_heading(index + 1, stop, _meta(route, result, index, stop), index == next_index)
                if not is_editing:
                    st.button("Edit", key=f"edit_btn_{stop.id}", icon=":material/edit:", on_click=on_edit,
                              args=(stop.id,), help=f"Change, move or remove stop {index + 1}")
            badges = ui.stop_badges(stop, is_next=index == next_index)
            if badges:
                st.markdown(badges)
            if is_editing:
                _edit_panel(route, index, stop)


def _edit_panel(route: RouteSession, index: int, stop: Stop) -> None:
    ss = st.session_state
    # The stop is the source of truth; the widgets show its current values.
    ss[f"priority_{stop.id}"] = stop.priority
    ss[f"lock_{stop.id}"] = stop.locked
    ss[f"delivered_{stop.id}"] = stop.delivered
    ss.setdefault(f"edit_{stop.id}", stop.address)

    with st.form(f"address_form_{stop.id}", border=False):
        st.text_input("Address", key=f"edit_{stop.id}")
        # Where the pin came from, so nobody mistakes a sample or fuzzy match for a verified address.
        st.caption(f"Location: {md(stop.location.source_description)}. Check the pin before driving.")
        st.form_submit_button("Save address", on_click=on_save_address, args=(stop.id,))
    st.segmented_control("Priority", PRIORITIES, key=f"priority_{stop.id}", on_change=on_priority, args=(stop.id,))
    st.toggle("Lock position", key=f"lock_{stop.id}", on_change=on_lock, args=(stop.id,), help=LOCK_HELP)
    st.toggle("Delivered", key=f"delivered_{stop.id}", on_change=on_delivered_toggle, args=(stop.id,),
              help="Delivered stops stay in place when you optimize.")

    st.markdown('<span class="rw-muted">Position in route</span>', unsafe_allow_html=True)
    with st.container(horizontal=True, gap="small"):
        st.button("Move up", key=f"up_{stop.id}", icon=":material/arrow_upward:", on_click=on_move,
                  args=(stop.id, -1), disabled=not route.can_move(stop.id, -1))
        st.button("Move down", key=f"down_{stop.id}", icon=":material/arrow_downward:", on_click=on_move,
                  args=(stop.id, 1), disabled=not route.can_move(stop.id, 1))
    if stop.locked:
        st.caption("Locked: unlock this stop to move it.")

    with st.container(horizontal=True, gap="small", horizontal_alignment="distribute", vertical_alignment="center"):
        st.button("Remove stop", key=f"remove_{stop.id}", icon=":material/delete:", on_click=on_remove,
                  args=(stop.id,), help="You can undo this right after.")
        st.button("Done", key=f"done_{stop.id}", icon=":material/check:", type="primary", on_click=on_done_editing)


def delivery_rows(route: RouteSession, result: RouteResult | None) -> None:
    """Read-only rows with one action each: mark a stop delivered out of order, or undo a delivery."""
    next_index = route.next_index
    for index, stop in enumerate(route.stops):
        is_next = index == next_index
        with st.container(key=f"rwstop_{_row_state(stop, is_next)}_{stop.id}"):
            with st.container(horizontal=True, vertical_alignment="top", gap="small", wrap=False):
                ui.stop_heading(index + 1, stop, _meta(route, result, index, stop), is_next)
                if stop.delivered or not is_next:
                    # One small "More" menu instead of a full-size button on every row.
                    with st.popover("More", icon=":material/more_horiz:", help=f"Actions for stop {index + 1}"):
                        if stop.delivered:
                            st.button("Mark pending", key=f"dl_pending_{stop.id}", icon=":material/undo:",
                                      on_click=on_mark_pending, args=(stop.id,))
                            st.caption("Puts this stop back on the list.")
                        else:
                            st.button("Mark delivered", key=f"dl_deliver_{stop.id}", icon=":material/check:",
                                      on_click=on_mark_delivered, args=(stop.id,))
                            st.caption("For a stop you delivered out of order.")
            badges = ui.stop_badges(stop, is_next=is_next)
            if badges:
                st.markdown(badges)
