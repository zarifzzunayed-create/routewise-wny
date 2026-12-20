"""Built-in scenario for the Research Lab. Works with no API key."""
from __future__ import annotations

from ..models import Location, Stop
from ..sample_data import SAMPLE_START_NAME, sample_location

SAMPLE_SCENARIO_NAME = "WNY sample: 10 stops, mixed priorities"

# (place, priority) in the order a driver might have typed them in.
# Urgent stops are spread out on purpose, so honoring priorities costs some distance.
SAMPLE_SCENARIO_STOPS = [
    ("Buffalo Zoo", "Normal"),
    ("Tifft Nature Preserve", "High"),
    ("Walden Galleria", "Urgent"),
    ("Canalside", "Normal"),
    ("Buffalo AKG Art Museum", "High"),
    ("Our Lady of Victory Basilica", "Normal"),
    ("Broadway Market", "Urgent"),
    ("Martin House", "Normal"),
    ("Larkin Square", "High"),
    ("Buffalo Museum of Science", "Normal"),
]


def sample_scenario() -> tuple[Location, list[Stop]]:
    """A fresh copy of the sample start and stops (sample data, approximate locations)."""
    start = sample_location(SAMPLE_START_NAME)
    stops = [
        Stop(location=sample_location(name), entry_number=i + 1, priority=priority, id=f"sample{i + 1}")
        for i, (name, priority) in enumerate(SAMPLE_SCENARIO_STOPS)
    ]
    return start, stops
