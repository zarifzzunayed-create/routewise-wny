"""Data shapes used across the app."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

MAX_STOPS = 10

# Priorities in the order they appear in the UI.
PRIORITIES = ["Normal", "High", "Urgent"]

# Lower rank = delivered earlier when the route is optimized.
PRIORITY_RANK = {"Urgent": 0, "High": 1, "Normal": 2}

# Where a location's coordinates came from. Shown to the driver so we never
# pretend a sample/approximate point was looked up by a real service.
SOURCE_DESCRIPTIONS = {
    "sample": "Sample location (approximate, demo only)",
    "coordinates": "Coordinates you entered",
    "openrouteservice": "Matched by OpenRouteService",
    "nominatim": "Matched by OpenStreetMap Nominatim",
}


@dataclass
class Location:
    """A place on the map."""

    address: str  # text sent to navigation apps (what the driver typed, or a sample address)
    lat: float
    lon: float
    label: str  # how the lookup service described the place
    source: str  # one of the SOURCE_DESCRIPTIONS keys

    @property
    def source_description(self) -> str:
        return SOURCE_DESCRIPTIONS.get(self.source, self.source)

    @property
    def is_sample(self) -> bool:
        return self.source == "sample"

    @property
    def coords(self) -> tuple[float, float]:
        return (self.lat, self.lon)


def _short_id() -> str:
    return uuid.uuid4().hex[:8]


@dataclass
class Stop:
    """One delivery stop."""

    location: Location
    entry_number: int  # 1 for the first stop the driver added, 2 for the second, ...
    priority: str = "Normal"
    locked: bool = False  # keep this stop's position when optimizing
    delivered: bool = False
    id: str = field(default_factory=_short_id)  # stable id for Streamlit widget keys

    @property
    def address(self) -> str:
        return self.location.address
