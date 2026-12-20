"""The shared input that every algorithm in a comparison receives."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RouteProblem:
    """One route to order.

    Index convention (same as optimizer.py): point 0 in `distance_m` is the
    start, and stop i (0-based, in the route's current order) is point i + 1.
    """

    distance_m: list[list[float]]  # the cost every algorithm minimizes / is measured with
    priority_ranks: list[int]  # 0 = Urgent, 1 = High, 2 = Normal
    entry_numbers: list[int]  # order the driver added the stops (1 = first)
    fixed_positions: frozenset[int] = field(default_factory=frozenset)  # positions that must not change
    return_to_start: bool = False

    @property
    def n(self) -> int:
        return len(self.priority_ranks)

    @property
    def free_positions(self) -> list[int]:
        return [p for p in range(self.n) if p not in self.fixed_positions]
