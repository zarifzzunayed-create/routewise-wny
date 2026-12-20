"""Turn raw numbers into driver-friendly text."""
from __future__ import annotations

import math

METERS_PER_MILE = 1609.344
NOT_DRIVABLE = "no road route"


def format_miles(meters: float | None) -> str:
    # Safety net: an unreachable value (inf) is never printed as a number.
    if meters is None or not math.isfinite(meters):
        return NOT_DRIVABLE
    return f"{meters / METERS_PER_MILE:.1f} mi"


def format_duration(seconds: float | None) -> str:
    if seconds is None or not math.isfinite(seconds):
        return NOT_DRIVABLE
    minutes = round(seconds / 60)
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02d} min"
