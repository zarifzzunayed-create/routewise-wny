"""Links that open a stop in a navigation app.

We send the address text (not our coordinates) whenever we have one, so the
navigation app does its own real lookup. That matters in preview mode, where
our sample coordinates are only approximate.
"""
from __future__ import annotations

from urllib.parse import urlencode

from .models import Location

GOOGLE_MAX_WAYPOINTS = 9  # Google Maps URLs allow up to 9 stops between origin and destination


def destination_text(location: Location) -> str:
    if location.source == "coordinates":
        return f"{location.lat:.6f},{location.lon:.6f}"
    return location.address


def google_maps_link(location: Location) -> str:
    """Opens Google Maps (app on phones) with driving directions from the current position."""
    query = urlencode({"api": 1, "destination": destination_text(location), "travelmode": "driving"})
    return f"https://www.google.com/maps/dir/?{query}"


def apple_maps_link(location: Location) -> str:
    return "https://maps.apple.com/?" + urlencode({"daddr": destination_text(location), "dirflg": "d"})


def waze_link(location: Location) -> str:
    if location.source == "coordinates":
        params = {"ll": f"{location.lat:.6f},{location.lon:.6f}", "navigate": "yes"}
    else:
        params = {"q": location.address, "navigate": "yes"}
    return "https://waze.com/ul?" + urlencode(params)


def google_maps_route_link(stops: list[Location]) -> str | None:
    """All remaining stops in one Google Maps trip, starting from the driver's current position."""
    if not stops:
        return None
    stops = stops[: GOOGLE_MAX_WAYPOINTS + 1]
    params = {"api": 1, "destination": destination_text(stops[-1]), "travelmode": "driving"}
    if len(stops) > 1:
        params["waypoints"] = "|".join(destination_text(s) for s in stops[:-1])
    return "https://www.google.com/maps/dir/?" + urlencode(params)
