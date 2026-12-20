from urllib.parse import parse_qs, urlparse

import pytest

from routewise import stops as stop_ops
from routewise.formatting import format_duration, format_miles
from routewise.geocoding import GeocodingError, SampleGeocoder, geocode, parse_coordinates
from routewise.models import Location, Stop
from routewise.navigation import google_maps_link, google_maps_route_link, waze_link
from routewise.routing import StraightLineRouter, haversine_m


def make_stops(n):
    return [
        Stop(location=Location(f"{i} Main St", 42.9, -78.8, f"Place {i}", "sample"), entry_number=i + 1)
        for i in range(n)
    ]


# ---- stop list operations -------------------------------------------------- #
def test_move_up_and_down():
    stops = make_stops(3)
    assert stop_ops.move_stop(stops, 2, -1)
    assert [s.entry_number for s in stops] == [1, 3, 2]
    assert not stop_ops.move_stop(stops, 0, -1)  # already at the top


def test_move_hops_over_locked_stop_and_locked_cannot_move():
    stops = make_stops(3)
    stops[1].locked = True
    assert not stop_ops.move_stop(stops, 1, 1)
    assert stop_ops.move_stop(stops, 2, -1)
    assert [s.entry_number for s in stops] == [3, 2, 1]  # stop 2 stayed in the middle


def test_restore_entry_order_and_reset_priorities():
    stops = make_stops(4)
    stops.reverse()
    stops[0].priority = "Urgent"
    stop_ops.restore_entry_order(stops)
    assert [s.entry_number for s in stops] == [1, 2, 3, 4]
    stop_ops.reset_priorities(stops)
    assert all(s.priority == "Normal" for s in stops)


def test_next_stop_index():
    stops = make_stops(3)
    assert stop_ops.next_stop_index(stops) == 0
    stops[0].delivered = True
    assert stop_ops.next_stop_index(stops) == 1
    for s in stops:
        s.delivered = True
    assert stop_ops.next_stop_index(stops) is None


# ---- geocoding -------------------------------------------------------------- #
def test_parse_coordinates():
    assert parse_coordinates("42.8864, -78.8784") == (42.8864, -78.8784)
    assert parse_coordinates("42.8864 -78.8784") == (42.8864, -78.8784)
    assert parse_coordinates("100, 50") is None
    assert parse_coordinates("65 Niagara Square") is None


def test_sample_geocoder_matches_and_is_labeled_sample():
    location = geocode("buffalo zoo", SampleGeocoder())
    assert location.label == "Buffalo Zoo"
    assert location.source == "sample"
    assert "approximate" in location.source_description


def test_sample_geocoder_rejects_unknown_address():
    with pytest.raises(GeocodingError):
        geocode("123 Nowhere Lane, Atlantis", SampleGeocoder())


def test_coordinates_work_offline():
    location = geocode("42.9, -78.85", SampleGeocoder())
    assert location.source == "coordinates"
    assert location.coords == (42.9, -78.85)


# ---- routing / formatting -------------------------------------------------- #
def test_straight_line_has_no_driving_time():
    a, b = (42.8864, -78.8784), (42.9322, -78.8762)
    assert 5000 < haversine_m(a, b) < 5200  # about 5.1 km
    result = StraightLineRouter().route([a, b, a])
    assert len(result.legs) == 2
    assert result.total_duration_s is None
    assert not result.is_road_route


def test_formatting():
    assert format_miles(1609.344) == "1.0 mi"
    assert format_duration(600) == "10 min"
    assert format_duration(3900) == "1 h 05 min"


# ---- navigation links ------------------------------------------------------- #
def test_navigation_links_use_address_text():
    location = Location("999 Broadway, Buffalo, NY", 42.89, -78.84, "Broadway Market", "sample")
    query = parse_qs(urlparse(google_maps_link(location)).query)
    assert query["destination"] == ["999 Broadway, Buffalo, NY"]
    assert query["travelmode"] == ["driving"]
    assert "q=999+Broadway" in waze_link(location)


def test_route_link_with_waypoints():
    stops = [Location(f"{i} Main St", 0, 0, "x", "sample") for i in range(3)]
    query = parse_qs(urlparse(google_maps_route_link(stops)).query)
    assert query["destination"] == ["2 Main St"]
    assert query["waypoints"] == ["0 Main St|1 Main St"]
