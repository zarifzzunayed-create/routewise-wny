"""The driver's route and every operation on it, as plain Python (no Streamlit).

A `RouteSession` holds everything about one route: start, stops, the
return-to-start setting, and whether the driver is planning or delivering.
The Streamlit pages keep one of these in session state and call its methods;
a future mobile app could keep one per user behind an API and call the same
methods (see docs/ARCHITECTURE.md).

Two states:
- "plan"     set the start, add/edit/reorder stops, optimize
- "deliver"  next stop, navigate, mark delivered, progress

Switching between them never changes stops, priorities, locks or delivery
status. Editing a route with delivered stops keeps them: delivered stops stay
in place when optimizing, and can be marked pending again.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import stops as stop_ops
from .models import MAX_STOPS, PRIORITIES, Location, Stop

PLAN, DELIVER = "plan", "deliver"


class RouteFullError(Exception):
    """Raised when adding a stop to a route that already has MAX_STOPS stops."""


@dataclass
class RemovedStop:
    """What `remove_stop` took out, so it can be put back (Undo)."""

    index: int
    stop: Stop


@dataclass
class ClearedStops:
    """What `clear_stops` removed, so it can be put back (Undo)."""

    stops: list[Stop]
    next_entry_number: int
    mode: str


@dataclass
class RouteSession:
    start: Location | None = None
    stops: list[Stop] = field(default_factory=list)  # in driving order
    return_to_start: bool = False
    mode: str = PLAN
    next_entry_number: int = 1
    optimized_signature: tuple | None = None  # plan_signature() right after the last optimize

    # ---- Questions about the route ------------------------------------- #
    def find(self, stop_id: str) -> int | None:
        for index, stop in enumerate(self.stops):
            if stop.id == stop_id:
                return index
        return None

    def get(self, stop_id: str) -> Stop | None:
        index = self.find(stop_id)
        return None if index is None else self.stops[index]

    @property
    def next_index(self) -> int | None:
        """The first stop in route order that hasn't been delivered."""
        return stop_ops.next_stop_index(self.stops)

    @property
    def delivered_count(self) -> int:
        return sum(stop.delivered for stop in self.stops)

    @property
    def pending_count(self) -> int:
        return len(self.stops) - self.delivered_count

    @property
    def is_full(self) -> bool:
        return len(self.stops) >= MAX_STOPS

    @property
    def is_complete(self) -> bool:
        return bool(self.stops) and self.pending_count == 0

    @property
    def can_start_deliveries(self) -> bool:
        return self.start is not None and self.pending_count > 0

    @property
    def effective_mode(self) -> str:
        """Delivery mode needs a start and stops; otherwise the driver is planning."""
        if self.mode == DELIVER and self.start is not None and self.stops:
            return DELIVER
        return PLAN

    def plan_signature(self) -> tuple:
        """Everything an optimized order depends on. Changes when any of it changes."""
        return (
            self.start.coords if self.start else None,
            self.return_to_start,
            tuple((s.id, s.location.coords, s.priority, s.locked, s.delivered) for s in self.stops),
        )

    @property
    def is_optimized(self) -> bool:
        return self.optimized_signature is not None and self.optimized_signature == self.plan_signature()

    # ---- Changes --------------------------------------------------------- #
    def set_start(self, location: Location) -> None:
        self.start = location

    def add_stop(self, location: Location) -> Stop:
        if self.is_full:
            raise RouteFullError(f"A route can have at most {MAX_STOPS} stops.")
        stop = Stop(location=location, entry_number=self.next_entry_number)
        self.next_entry_number += 1
        self.stops.append(stop)
        return stop

    def update_location(self, stop_id: str, location: Location) -> Stop | None:
        stop = self.get(stop_id)
        if stop:
            stop.location = location
        return stop

    def remove_stop(self, stop_id: str) -> RemovedStop | None:
        index = self.find(stop_id)
        if index is None:
            return None
        return RemovedStop(index, self.stops.pop(index))

    def restore_removed(self, removed: RemovedStop) -> bool:
        """Put a removed stop back where it was (Undo). False if it can't be."""
        if self.is_full or self.find(removed.stop.id) is not None:
            return False
        self.stops.insert(min(removed.index, len(self.stops)), removed.stop)
        return True

    def set_priority(self, stop_id: str, priority: str) -> None:
        stop = self.get(stop_id)
        if stop and priority in PRIORITIES:
            stop.priority = priority

    def set_locked(self, stop_id: str, locked: bool) -> None:
        stop = self.get(stop_id)
        if stop:
            stop.locked = locked

    def set_delivered(self, stop_id: str, delivered: bool) -> None:
        stop = self.get(stop_id)
        if stop:
            stop.delivered = delivered

    def can_move(self, stop_id: str, direction: int) -> bool:
        index = self.find(stop_id)
        return index is not None and stop_ops.move_target(self.stops, index, direction) is not None

    def move(self, stop_id: str, direction: int) -> bool:
        """Move a stop up (-1) or down (+1). Locked stops don't move; others hop over them."""
        index = self.find(stop_id)
        return index is not None and stop_ops.move_stop(self.stops, index, direction)

    def reset_priorities(self) -> None:
        stop_ops.reset_priorities(self.stops)

    def restore_entry_order(self) -> None:
        stop_ops.restore_entry_order(self.stops)

    def order_ids(self) -> list[str]:
        return [stop.id for stop in self.stops]

    def apply_order(self, order: list[int]) -> None:
        """Reorder stops: `order` lists current indices in their new order."""
        if sorted(order) != list(range(len(self.stops))):
            raise ValueError("order must be a permutation of the current stop positions")
        self.stops = [self.stops[i] for i in order]

    def restore_order(self, stop_ids: list[str]) -> bool:
        """Put stops back in an earlier order (Undo). False if stops were added or removed since."""
        if sorted(stop_ids) != sorted(self.order_ids()):
            return False
        by_id = {stop.id: stop for stop in self.stops}
        self.stops = [by_id[i] for i in stop_ids]
        return True

    def mark_optimized(self) -> None:
        self.optimized_signature = self.plan_signature()

    def clear_stops(self) -> ClearedStops:
        """Remove every stop. The start location stays. Returns what was removed (for Undo)."""
        cleared = ClearedStops(self.stops, self.next_entry_number, self.mode)
        self.stops = []
        self.next_entry_number = 1
        self.mode = PLAN
        self.optimized_signature = None
        return cleared

    def restore_cleared(self, cleared: ClearedStops) -> bool:
        """Undo clear_stops(), as long as no new stops were added since."""
        if self.stops:
            return False
        self.stops = list(cleared.stops)
        self.next_entry_number = cleared.next_entry_number
        self.mode = cleared.mode
        return True

    def load(self, start: Location, locations: list[Location]) -> None:
        """Replace the route with a new start and stops (e.g. the sample route)."""
        self.start = start
        self.stops = [Stop(location=loc, entry_number=i + 1) for i, loc in enumerate(locations)]
        self.next_entry_number = len(self.stops) + 1
        self.mode = PLAN
        self.optimized_signature = None

    def start_deliveries(self) -> bool:
        if not self.can_start_deliveries:
            return False
        self.mode = DELIVER
        return True

    def edit_route(self) -> None:
        self.mode = PLAN
