"""Simple operations on the list of stops. No Streamlit here, so it's easy to test."""
from __future__ import annotations

from .models import Stop


def move_target(stops: list[Stop], index: int, direction: int) -> int | None:
    """Where stops[index] would land when moved up (-1) or down (+1).

    Locked stops never move, and moving an unlocked stop hops over locked ones.
    Returns None when the move isn't possible.
    """
    if stops[index].locked:
        return None
    target = index + direction
    while 0 <= target < len(stops) and stops[target].locked:
        target += direction
    if not 0 <= target < len(stops):
        return None
    return target


def move_stop(stops: list[Stop], index: int, direction: int) -> bool:
    """Move a stop up (-1) or down (+1). Returns True if something moved."""
    target = move_target(stops, index, direction)
    if target is None:
        return False
    stops[index], stops[target] = stops[target], stops[index]
    return True


def restore_entry_order(stops: list[Stop]) -> None:
    """Put stops back in the order they were added."""
    stops.sort(key=lambda stop: stop.entry_number)


def reset_priorities(stops: list[Stop]) -> None:
    for stop in stops:
        stop.priority = "Normal"


def next_stop_index(stops: list[Stop]) -> int | None:
    """The first stop in route order that hasn't been delivered yet."""
    for index, stop in enumerate(stops):
        if not stop.delivered:
            return index
    return None
