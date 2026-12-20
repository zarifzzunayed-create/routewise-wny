"""Turn raw numbers into driver-friendly text."""
from __future__ import annotations

METERS_PER_MILE = 1609.344


def format_miles(meters: float) -> str:
    return f"{meters / METERS_PER_MILE:.1f} mi"


def format_duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02d} min"
