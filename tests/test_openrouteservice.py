"""Checks the OpenRouteService code with fake responses (no network, no key needed)."""
import math

import pytest
import requests

from routewise import geocoding, routing
from routewise.config import Settings


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload, self.status_code = payload, status
        self.ok = status < 400

    def json(self):
        return self._payload

    def raise_for_status(self):
        if not self.ok:
            raise requests.HTTPError(response=self)


def test_route_parses_geometry_and_legs(monkeypatch):
    payload = {
        "features": [{
            "geometry": {"coordinates": [[-78.87, 42.88], [-78.86, 42.90], [-78.85, 42.93]]},
            "properties": {"segments": [{"distance": 3000, "duration": 300}, {"distance": 4000, "duration": 420}]},
        }]
    }
    monkeypatch.setattr(routing.requests, "post", lambda *a, **k: FakeResponse(payload))
    result = routing.OpenRouteServiceRouter("test-key").route([(42.88, -78.87), (42.90, -78.86), (42.93, -78.85)])
    assert result.is_road_route
    assert result.geometry[0] == (42.88, -78.87)  # converted from [lon, lat]
    assert result.total_distance_m == 7000
    assert result.total_duration_s == 720


def test_route_error_raises_routing_error(monkeypatch):
    payload = {"error": {"message": "Quota exceeded"}}
    monkeypatch.setattr(routing.requests, "post", lambda *a, **k: FakeResponse(payload, status=429))
    with pytest.raises(routing.RoutingError, match="daily quota reached"):
        routing.OpenRouteServiceRouter("test-key").route([(42.88, -78.87), (42.90, -78.86)])


def test_matrix_marks_unreachable_as_infinite(monkeypatch):
    payload = {"durations": [[0, None], [60, 0]]}
    monkeypatch.setattr(routing.requests, "post", lambda *a, **k: FakeResponse(payload))
    matrix = routing.OpenRouteServiceRouter("test-key").matrix([(42.88, -78.87), (42.90, -78.86)])
    assert matrix[0][1] == math.inf and matrix[1][0] == 60


def test_geocoder_parses_first_feature(monkeypatch):
    payload = {"features": [{"geometry": {"coordinates": [-78.84, 42.89]}, "properties": {"label": "999 Broadway, Buffalo, NY, USA"}}]}
    monkeypatch.setattr(geocoding.requests, "get", lambda *a, **k: FakeResponse(payload))
    location = geocoding.OpenRouteServiceGeocoder("test-key").lookup("999 broadway buffalo")
    assert location.coords == (42.89, -78.84)
    assert location.source == "openrouteservice"
    assert location.address == "999 broadway buffalo"  # typed text goes to navigation apps


def test_service_selection():
    assert not geocoding.get_geocoder(Settings())[0].is_live
    assert not routing.get_router(Settings())[0].is_live
    assert geocoding.get_geocoder(Settings(ors_api_key="k"))[0].is_live
    assert routing.get_router(Settings(ors_api_key="k"))[0].is_live
    assert geocoding.get_geocoder(Settings(geocoder="nominatim"))[0].name == "OpenStreetMap Nominatim"
    router, warning = routing.get_router(Settings(router="openrouteservice"))
    assert not router.is_live and warning


# ---- error handling for the planner's road route ------------------------------ #
KEY = "secret-test-key-123"


def fail_with(monkeypatch, status, payload):
    monkeypatch.setattr(routing.requests, "post", lambda *a, **k: FakeResponse(payload, status=status))


def route_error(monkeypatch):
    with pytest.raises(routing.RoutingError) as info:
        routing.OpenRouteServiceRouter(KEY).route([(42.88, -78.87), (42.90, -78.86)])
    return str(info.value)


def test_rejected_key_message_never_contains_the_key(monkeypatch):
    fail_with(monkeypatch, 403, {"error": {"message": f"Key {KEY} is not allowed"}})
    message = route_error(monkeypatch)
    assert "rejected the API key" in message and KEY not in message


def test_unroutable_point_and_quota_messages(monkeypatch):
    fail_with(monkeypatch, 404, {"error": {"code": 2010, "message": "Could not find routable point within a radius of 350.0 meters"}})
    assert "too far from a drivable road" in route_error(monkeypatch)
    fail_with(monkeypatch, 429, {})
    assert "quota" in route_error(monkeypatch)


def test_timeout_and_bad_json_become_routing_errors(monkeypatch):
    def timeout(*a, **k):
        raise requests.Timeout("slow")

    monkeypatch.setattr(routing.requests, "post", timeout)
    assert "didn't answer in time" in route_error(monkeypatch)

    class NotJson(FakeResponse):
        def json(self):
            raise ValueError("not json")

    monkeypatch.setattr(routing.requests, "post", lambda *a, **k: NotJson(None))
    assert "isn't valid JSON" in route_error(monkeypatch)


def test_malformed_geometry_is_a_routing_error(monkeypatch):
    payload = {"features": [{"geometry": {"coordinates": [["x", "y"]]}, "properties": {"segments": [{}]}}]}
    monkeypatch.setattr(routing.requests, "post", lambda *a, **k: FakeResponse(payload))
    assert "unexpected response" in route_error(monkeypatch)


def test_preview_route_is_labeled_approximate():
    result = routing.preview_route([(42.88, -78.87), (42.90, -78.86)], "service down")
    assert not result.is_road_route
    assert result.total_duration_s is None
    assert result.warnings == ["service down"]


def test_recent_failures_expire_and_are_per_route():
    failures = routing.RecentFailures(retry_after_s=60)
    failures.add("route A", "boom", now=100)
    assert failures.get("route A", now=130) == "boom"
    assert failures.seconds_until_retry("route A", now=130) == 30
    assert failures.get("route B", now=130) is None  # a changed route is tried right away
    assert failures.get("route A", now=161) is None  # expired: try again
    failures.clear()
    assert failures.get("route A", now=130) is None
