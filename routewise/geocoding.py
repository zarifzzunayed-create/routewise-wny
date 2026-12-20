"""Address lookup ("geocoding"): typed text -> map coordinates.

Three interchangeable lookups are included. Each has a `lookup(text)` method
that returns a `Location` or raises `GeocodingError`:

- SampleGeocoder            offline, matches a small list of sample WNY places
- OpenRouteServiceGeocoder  real lookup, needs ORS_API_KEY
- NominatimGeocoder         real lookup via OpenStreetMap, no key, max 1 request/second

To add another service (Google, Mapbox, ...), write a class with the same
`name`, `is_live` and `lookup()` members and return it from `get_geocoder()`.
"""
from __future__ import annotations

import re
import threading
import time

import requests

from .config import Settings
from .models import Location
from .sample_data import SAMPLE_PLACES

# Bias real lookups toward Buffalo / Western New York.
WNY_FOCUS = (42.8864, -78.8784)  # lat, lon
REQUEST_TIMEOUT_SECONDS = 10


class GeocodingError(Exception):
    """Raised when an address can't be turned into a location."""


# --------------------------------------------------------------------------- #
# Coordinates typed directly, e.g. "42.8864, -78.8784"
# --------------------------------------------------------------------------- #
_COORD_PATTERN = re.compile(r"^\s*(-?\d{1,3}(?:\.\d+)?)\s*[, ]\s*(-?\d{1,3}(?:\.\d+)?)\s*$")


def parse_coordinates(text: str) -> tuple[float, float] | None:
    """Return (lat, lon) if the text is a coordinate pair, else None."""
    match = _COORD_PATTERN.match(text)
    if not match:
        return None
    lat, lon = float(match.group(1)), float(match.group(2))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


# --------------------------------------------------------------------------- #
# Offline sample lookup
# --------------------------------------------------------------------------- #
def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


class SampleGeocoder:
    name = "Sample data (offline)"
    is_live = False

    def lookup(self, text: str) -> Location:
        query = _normalize(text)
        if not query:
            raise GeocodingError("Type an address first.")
        for place_name, address, lat, lon in SAMPLE_PLACES:
            name_n, address_n = _normalize(place_name), _normalize(address)
            if query in name_n or query in address_n or name_n in query:
                return Location(address=address, lat=lat, lon=lon, label=place_name, source="sample")
        raise GeocodingError(
            f'"{text}" isn\'t in the built-in sample list. In preview mode, use a sample place '
            "(see 'Sample addresses'), type coordinates like 42.8864, -78.8784, "
            "or set up a real address lookup service (see README)."
        )


# --------------------------------------------------------------------------- #
# OpenRouteService (https://openrouteservice.org) - needs ORS_API_KEY
# --------------------------------------------------------------------------- #
class OpenRouteServiceGeocoder:
    name = "OpenRouteService"
    is_live = True
    URL = "https://api.openrouteservice.org/geocode/search"

    def __init__(self, api_key: str):
        self._api_key = api_key

    def lookup(self, text: str) -> Location:
        params = {
            "text": text,
            "size": 1,
            "boundary.country": "US",
            "focus.point.lat": WNY_FOCUS[0],
            "focus.point.lon": WNY_FOCUS[1],
        }
        try:
            response = requests.get(
                self.URL,
                params=params,
                headers={"Authorization": self._api_key},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            features = response.json().get("features", [])
        except requests.RequestException as error:
            raise GeocodingError(f"OpenRouteService address lookup failed: {_describe(error)}") from error
        if not features:
            raise GeocodingError(f'OpenRouteService found no match for "{text}".')
        lon, lat = features[0]["geometry"]["coordinates"]
        label = features[0].get("properties", {}).get("label", text)
        return Location(address=text, lat=lat, lon=lon, label=label, source="openrouteservice")


# --------------------------------------------------------------------------- #
# OpenStreetMap Nominatim (https://nominatim.org) - free, no key, 1 request/sec
# --------------------------------------------------------------------------- #
class NominatimGeocoder:
    name = "OpenStreetMap Nominatim"
    is_live = True
    URL = "https://nominatim.openstreetmap.org/search"
    _lock = threading.Lock()
    _last_request = 0.0

    def __init__(self, user_agent: str):
        self._user_agent = user_agent

    def lookup(self, text: str) -> Location:
        params = {
            "q": text,
            "format": "jsonv2",
            "limit": 1,
            "countrycodes": "us",
            # Prefer results in the WNY area: left, top, right, bottom
            "viewbox": "-79.4,43.4,-78.4,42.4",
        }
        with self._lock:  # respect the 1 request per second usage policy
            wait = 1.0 - (time.monotonic() - NominatimGeocoder._last_request)
            if wait > 0:
                time.sleep(wait)
            NominatimGeocoder._last_request = time.monotonic()
        try:
            response = requests.get(
                self.URL,
                params=params,
                headers={"User-Agent": self._user_agent},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            results = response.json()
        except requests.RequestException as error:
            raise GeocodingError(f"Nominatim address lookup failed: {_describe(error)}") from error
        if not results:
            raise GeocodingError(f'Nominatim found no match for "{text}".')
        best = results[0]
        return Location(
            address=text,
            lat=float(best["lat"]),
            lon=float(best["lon"]),
            label=best.get("display_name", text),
            source="nominatim",
        )


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _describe(error: requests.RequestException) -> str:
    """Short, key-free description of a request error."""
    response = getattr(error, "response", None)
    if response is not None:
        return f"HTTP {response.status_code}"
    return error.__class__.__name__


def geocode(text: str, geocoder) -> Location:
    """Look up an address. Typed coordinates always work, even offline."""
    text = text.strip()
    if not text:
        raise GeocodingError("Type an address first.")
    coords = parse_coordinates(text)
    if coords:
        lat, lon = coords
        return Location(
            address=f"{lat:.6f},{lon:.6f}",
            lat=lat,
            lon=lon,
            label=f"Coordinates {lat:.5f}, {lon:.5f}",
            source="coordinates",
        )
    return geocoder.lookup(text)


def get_geocoder(settings: Settings):
    """Pick the address lookup based on settings. Returns (geocoder, warning_or_None)."""
    choice = settings.geocoder
    if choice in ("auto", "openrouteservice") and settings.ors_api_key:
        return OpenRouteServiceGeocoder(settings.ors_api_key), None
    if choice == "openrouteservice":
        return SampleGeocoder(), "ROUTEWISE_GEOCODER=openrouteservice but ORS_API_KEY is not set; using sample data."
    if choice == "nominatim":
        return NominatimGeocoder(settings.nominatim_user_agent), None
    if choice not in ("auto", "sample"):
        return SampleGeocoder(), f"Unknown ROUTEWISE_GEOCODER '{choice}'; using sample data."
    return SampleGeocoder(), None
