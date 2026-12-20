"""Distances, travel times and the route line drawn on the map.

Two interchangeable routers are included. Both work with plain (lat, lon) tuples:

- StraightLineRouter        offline; straight-line ("as the crow flies") distances.
                            NOT a road route and gives NO driving time.
- OpenRouteServiceRouter    real road routes, distances and driving times (needs ORS_API_KEY)

Each router has:
    matrix(points) -> cost[i][j]  travel cost between every pair of points (used by the optimizer);
                                  inf = no road connection (see reachability.py)
    route(points)  -> RouteResult  legs + line geometry for points in visiting order
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import requests

from .config import Settings
from .reachability import UNREACHABLE, is_reachable

REQUEST_TIMEOUT_SECONDS = 15
EARTH_RADIUS_M = 6_371_000

Point = tuple[float, float]  # (lat, lon)


class RoutingError(Exception):
    """Raised when a routing service can't produce a route."""


@dataclass
class Leg:
    distance_m: float
    duration_s: float | None  # None = unknown (no reliable driving time)


@dataclass
class RouteResult:
    legs: list[Leg]  # leg i goes from point i to point i+1
    geometry: list[Point]  # line to draw on the map
    is_road_route: bool  # True only if a routing service calculated real roads
    source: str  # human-readable name of where the numbers came from
    warnings: list[str] = field(default_factory=list)

    @property
    def total_distance_m(self) -> float:
        return sum(leg.distance_m for leg in self.legs)

    @property
    def total_duration_s(self) -> float | None:
        if any(leg.duration_s is None for leg in self.legs):
            return None
        return sum(leg.duration_s for leg in self.legs)


def haversine_m(a: Point, b: Point) -> float:
    """Straight-line distance in meters between two (lat, lon) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


class StraightLineRouter:
    name = "Straight-line approximation"
    is_live = False

    def matrix(self, points: list[Point]) -> list[list[float]]:
        return [[haversine_m(a, b) for b in points] for a in points]

    def distance_and_duration_matrix(self, points: list[Point]):
        """Straight-line meters; no durations (there's no reliable driving time)."""
        return self.matrix(points), None

    def route(self, points: list[Point]) -> RouteResult:
        legs = [Leg(haversine_m(a, b), None) for a, b in zip(points, points[1:])]
        return RouteResult(legs=legs, geometry=list(points), is_road_route=False, source=self.name)


class OpenRouteServiceRouter:
    name = "OpenRouteService"
    is_live = True
    BASE_URL = "https://api.openrouteservice.org/v2"
    PROFILE = "driving-car"

    def __init__(self, api_key: str):
        self._api_key = api_key

    def _post(self, path: str, body: dict) -> dict:
        try:
            response = requests.post(
                f"{self.BASE_URL}/{path}",
                json=body,
                headers={"Authorization": self._api_key, "Content-Type": "application/json"},
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.Timeout as error:
            raise RoutingError("OpenRouteService didn't answer in time") from error
        except requests.ConnectionError as error:
            raise RoutingError("couldn't connect to OpenRouteService (check the internet connection)") from error
        except requests.RequestException as error:
            raise RoutingError(f"request to OpenRouteService failed ({error.__class__.__name__})") from error
        if not response.ok:
            raise RoutingError(self._explain_failure(response))
        try:
            return response.json()
        except ValueError as error:
            raise RoutingError("OpenRouteService sent a response that isn't valid JSON") from error

    def _explain_failure(self, response) -> str:
        """Plain-English reason for an HTTP error. Never includes the API key."""
        status = response.status_code
        try:
            detail = str(response.json().get("error", {}).get("message", ""))
        except (ValueError, AttributeError):
            detail = ""
        if self._api_key:
            detail = detail.replace(self._api_key, "[hidden]")
        if status in (401, 403):
            return f"OpenRouteService rejected the API key (HTTP {status}); check ORS_API_KEY"
        if status == 429:
            return "OpenRouteService rate limit or daily quota reached (HTTP 429)"
        if "routable point" in detail.lower():
            return "a location is too far from a drivable road for OpenRouteService to route it"
        if "route could not be found" in detail.lower() or "unable to find a route" in detail.lower():
            return "OpenRouteService found no drivable road route between some of these stops"
        if status >= 500:
            return f"OpenRouteService is having problems (HTTP {status})"
        return f"OpenRouteService returned HTTP {status}" + (f": {detail[:150]}" if detail else "")

    def _matrix(self, points: list[Point], metric: str) -> dict:
        return self._post(
            f"matrix/{self.PROFILE}",
            {"locations": [[lon, lat] for lat, lon in points], "metrics": metric.split(",")},
        )

    @staticmethod
    def _clean(rows, what: str, size: int) -> list[list[float]]:
        """Check the matrix shape and mark pairs with no road route as UNREACHABLE (inf).

        OpenRouteService returns null for a pair it can't connect by road. That
        pair must never look like a real leg, so it becomes inf rather than a
        large-but-finite placeholder that could be added into a total.
        """
        if not rows or len(rows) != size or any(not isinstance(row, list) or len(row) != size for row in rows):
            raise RoutingError(f"OpenRouteService returned no usable {what}")
        try:
            return [[UNREACHABLE if v is None or v < 0 else float(v) for v in row] for row in rows]
        except (TypeError, ValueError) as error:
            raise RoutingError(f"OpenRouteService returned invalid {what}") from error

    def matrix(self, points: list[Point]) -> list[list[float]]:
        """Driving time in seconds between every pair of points (inf = no road connection)."""
        return self._clean(self._matrix(points, "duration").get("durations"), "travel times", len(points))

    def distance_and_duration_matrix(self, points: list[Point]):
        """Road distance (meters) and driving time (seconds) between every pair of points.

        If either value is missing for a pair, the pair is unreachable in BOTH
        matrices, so a leg is never drivable by distance but timeless (or vice versa).
        """
        data = self._matrix(points, "distance,duration")
        distances = self._clean(data.get("distances"), "distances", len(points))
        durations = self._clean(data.get("durations"), "travel times", len(points))
        for a, row in enumerate(distances):
            for b in range(len(row)):
                if not (is_reachable(distances[a][b]) and is_reachable(durations[a][b])):
                    distances[a][b] = durations[a][b] = UNREACHABLE
        return distances, durations

    def route(self, points: list[Point]) -> RouteResult:
        data = self._post(
            f"directions/{self.PROFILE}/geojson",
            {"coordinates": [[lon, lat] for lat, lon in points]},
        )
        try:
            feature = data["features"][0]
            geometry = [(float(lat), float(lon)) for lon, lat, *_ in feature["geometry"]["coordinates"]]
            segments = feature["properties"].get("segments", [])
            legs = [Leg(float(s.get("distance", 0.0)), float(s.get("duration", 0.0))) for s in segments]
        except (KeyError, IndexError, TypeError, ValueError, AttributeError) as error:
            raise RoutingError("unexpected response from OpenRouteService") from error
        if len(legs) != len(points) - 1 or len(geometry) < 2:
            raise RoutingError("OpenRouteService's route didn't match the stops sent")
        return RouteResult(legs=legs, geometry=geometry, is_road_route=True, source=self.name)


def preview_route(points: list[Point], reason: str | None = None) -> RouteResult:
    """Straight-line preview for the map. `reason` explains why there's no road route."""
    result = StraightLineRouter().route(points)
    if reason:
        result.warnings.append(reason)
    return result


class RecentFailures:
    """Remembers failed road-route requests for a short while.

    Without this, every click would wait for a broken or unreachable service
    again. A *different* route (new order, stops or start) is always tried right away.
    """

    def __init__(self, retry_after_s: float = 60):
        self.retry_after_s = retry_after_s
        self._failures: dict = {}  # key -> (time, reason)

    def get(self, key, now: float) -> str | None:
        """The failure reason if this exact route failed recently, else None."""
        entry = self._failures.get(key)
        if entry is None or now - entry[0] >= self.retry_after_s:
            return None
        return entry[1]

    def seconds_until_retry(self, key, now: float) -> int:
        entry = self._failures.get(key)
        return 0 if entry is None else max(0, int(self.retry_after_s - (now - entry[0])))

    def add(self, key, reason: str, now: float) -> None:
        self._failures[key] = (now, reason)

    def clear(self, key=None) -> None:
        if key is None:
            self._failures.clear()
        else:
            self._failures.pop(key, None)


def get_router(settings: Settings):
    """Pick the router based on settings. Returns (router, warning_or_None)."""
    choice = settings.router
    if choice in ("auto", "openrouteservice") and settings.ors_api_key:
        return OpenRouteServiceRouter(settings.ors_api_key), None
    if choice == "openrouteservice":
        return StraightLineRouter(), "ROUTEWISE_ROUTER=openrouteservice but ORS_API_KEY is not set; using straight lines."
    if choice not in ("auto", "straight_line"):
        return StraightLineRouter(), f"Unknown ROUTEWISE_ROUTER '{choice}'; using straight lines."
    return StraightLineRouter(), None
