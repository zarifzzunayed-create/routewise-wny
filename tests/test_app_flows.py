"""End-to-end checks of the real Streamlit pages with a SIMULATED OpenRouteService.

No API key or network is used: `requests.post` is replaced by FakeORS, which can
pretend some roads don't exist. Streamlit's AppTest runs the actual app scripts.
"""
import math
import re
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from routewise import routing
from routewise.routing import haversine_m
from routewise.sample_data import SAMPLE_ROUTE_NAMES, SAMPLE_START_NAME, sample_location

ROOT = Path(__file__).resolve().parent.parent
LAB = "app_pages/research_lab.py"


def lonlat(name):
    loc = sample_location(name)
    return (loc.lon, loc.lat)


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload, self.status_code, self.ok = payload, status, status < 400

    def json(self):
        return self._payload


class FakeORS:
    """Matrix + directions endpoints. `isolated` points have no road to anywhere; `blocked` pairs have none."""

    def __init__(self):
        self.isolated, self.blocked, self.calls = set(), set(), []

    def no_road(self, a, b):
        a, b = tuple(a), tuple(b)
        return a != b and (a in self.isolated or b in self.isolated or frozenset((a, b)) in self.blocked)

    def post(self, url, json=None, headers=None, timeout=None):
        assert headers["Authorization"] == "fake-test-key"
        self.calls.append(url)
        if "/matrix/" in url:
            locs = json["locations"]
            dist = [[None if self.no_road(a, b) else haversine_m((a[1], a[0]), (b[1], b[0])) * 1.3 for b in locs] for a in locs]
            payload = {}
            if "distance" in json["metrics"]:
                payload["distances"] = dist
            if "duration" in json["metrics"]:
                payload["durations"] = [[None if d is None else d / 13.4 for d in row] for row in dist]
            return FakeResponse(payload)
        coords = json["coordinates"]
        for i, (a, b) in enumerate(zip(coords, coords[1:])):
            if self.no_road(a, b):
                message = f"Route could not be found - Unable to find a route between points {i} and {i + 1}."
                return FakeResponse({"error": {"code": 2009, "message": message}}, status=404)
        segments = [{"distance": haversine_m((a[1], a[0]), (b[1], b[0])) * 1.3, "duration": 120.0} for a, b in zip(coords, coords[1:])]
        return FakeResponse({"features": [{"geometry": {"coordinates": coords}, "properties": {"segments": segments}}]})


@pytest.fixture
def fake_ors(monkeypatch):
    fake = FakeORS()
    monkeypatch.setattr(routing.requests, "post", fake.post)
    return fake


def start_app(monkeypatch, live: bool) -> AppTest:
    if live:
        monkeypatch.setenv("ORS_API_KEY", "fake-test-key")
    else:
        monkeypatch.delenv("ORS_API_KEY", raising=False)
    monkeypatch.setenv("ROUTEWISE_GEOCODER", "sample")  # never call a real geocoder
    st.cache_resource.clear()  # services are cached per process; re-read the settings
    st.cache_data.clear()
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception
    return at


def click(at, label):
    next(b for b in at.button if b.label == label).click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def messages(at, kind):
    return [m.value.replace("\\", "") for m in getattr(at, kind)]


def order_names(at):
    return [s.location.label for s in at.session_state["stops"]]


def map_html(at):
    return at.get("iframe")[0].proto.srcdoc


def assert_no_placeholder_numbers(df):
    """No cell may show inf, nan or an absurd distance (a large placeholder leaking through)."""
    for value in df.astype(str).values.ravel():
        assert "inf" not in value.lower() and "nan" not in value.lower(), value
        for miles in re.findall(r"([\d,]+\.\d) mi", value):
            assert float(miles.replace(",", "")) < 1000, value


# --------------------------------------------------------------------------- #
# Preview mode (no key) keeps working and is labeled
# --------------------------------------------------------------------------- #
def test_preview_mode_planner_and_lab(monkeypatch):
    at = start_app(monkeypatch, live=False)
    click(at, "Load sample route")
    assert "Approximate preview" in map_html(at)
    assert at.metric[0].label == "Straight-line distance"

    click(at, "✨ Optimize route")
    text = " ".join(messages(at, "success") + messages(at, "info"))
    assert "Exhaustive search" in text  # 6 Normal stops = 720 orders: every one is checked

    at.switch_page(LAB).run()
    click(at, "▶ Run comparison")
    df = at.dataframe[0].value
    assert all(str(v).startswith("≈") for v in df.iloc[:, 1])  # straight-line, labeled approximate
    assert "Method" in df.columns
    assert_no_placeholder_numbers(df)


def test_heuristic_is_labeled_not_guaranteed(monkeypatch):
    at = start_app(monkeypatch, live=False)
    click(at, "Load sample route")
    for name in ["Martin House", "Larkin Square", "Shea's Buffalo Theatre", "Buffalo Zoo"][:4]:
        at.text_input(key="new_stop_input").input(name)
        click(at, "➕ Add stop")
    assert len(at.session_state["stops"]) == 10  # 10 Normal stops: 3.6 million orders -> heuristic
    click(at, "✨ Optimize route")
    text = " ".join(messages(at, "success") + messages(at, "info"))
    assert "Heuristic search" in text and "not guaranteed" in text
    assert "lowest-cost order under those rules" not in text


# --------------------------------------------------------------------------- #
# Simulated road network with missing connections
# --------------------------------------------------------------------------- #
def test_optimizer_avoids_a_missing_road(monkeypatch, fake_ors):
    at = start_app(monkeypatch, live=True)
    click(at, "Load sample route")
    # The obvious neighbours Canalside <-> Larkin Square have no road between them.
    fake_ors.blocked.add(frozenset((lonlat("Canalside"), lonlat("Larkin Square"))))
    click(at, "✨ Optimize route")
    assert not messages(at, "error")
    names = order_names(at)
    pairs = set(zip(names, names[1:]))
    assert ("Canalside", "Larkin Square") not in pairs and ("Larkin Square", "Canalside") not in pairs
    assert "Road route · OpenRouteService" in map_html(at)


def test_unreachable_stop_is_explained_and_order_kept(monkeypatch, fake_ors):
    fake_ors.isolated.add(lonlat("Broadway Market"))  # set before the first request (routes are cached)
    at = start_app(monkeypatch, live=True)
    click(at, "Load sample route")
    before = order_names(at)

    # Planner map: the road request fails -> labeled preview with the reason, no stale road line.
    html = map_html(at)
    assert "Approximate preview" in html and "Road route ·" not in html
    assert any("no drivable road route" in w for w in messages(at, "warning"))

    click(at, "✨ Optimize route")
    error = " ".join(messages(at, "error"))
    assert "Couldn't find a drivable route" in error and "Broadway Market" in error
    assert "Your stop order was not changed" in error
    assert order_names(at) == before


def test_lab_never_shows_placeholder_numbers_for_unreachable(monkeypatch, fake_ors):
    at = start_app(monkeypatch, live=True)
    click(at, "Load sample route")
    fake_ors.isolated.add(lonlat("Broadway Market"))
    at.switch_page(LAB).run()
    at.radio(key="lab_source").set_value("My current route")
    at.run()
    click(at, "▶ Run comparison")

    df = at.dataframe[0].value
    assert_no_placeholder_numbers(df)
    assert all("no road" in str(v) or "no drivable" in str(v) for v in df.iloc[:, 1])
    assert all(str(v).startswith("—") for v in df["Driving time"])
    assert any("None of these orders can be driven" in e for e in messages(at, "error"))
    assert any("No drivable road connection" in w and "Broadway Market" in w for w in messages(at, "warning"))
    assert all(b.disabled for b in at.button if b.label == "Apply this order to my route")


def test_lab_marks_only_the_orders_that_use_a_missing_road(monkeypatch, fake_ors):
    at = start_app(monkeypatch, live=True)
    click(at, "Load sample route")
    stops = at.session_state["stops"]
    # The current (entry) order drives stop 1 -> stop 2; remove that road.
    fake_ors.blocked.add(frozenset((lonlat(stops[0].location.label), lonlat(stops[1].location.label))))
    at.switch_page(LAB).run()
    at.radio(key="lab_source").set_value("My current route")
    at.run()
    click(at, "▶ Run comparison")

    df = at.dataframe[0].value.set_index("Approach")
    assert_no_placeholder_numbers(df.reset_index())
    assert "no road" in df.loc["Your current order"].iloc[0]
    for name in ["RouteWise priority-aware", "Exact shortest distance"]:
        assert df.loc[name].iloc[0].endswith(" mi") and "min" in df.loc[name]["Driving time"]
    assert df.loc["Exact shortest distance"]["vs. shortest"] == "shortest"
    buttons = {b.key: b for b in at.button if b.label == "Apply this order to my route"}
    assert not buttons["apply_exact"].disabled
    if "no road" in df.loc["Original entry order"].iloc[0]:
        assert buttons["apply_entry"].disabled


# --------------------------------------------------------------------------- #
# Existing experience: priorities, locks, navigation, Apply/Undo, page switching
# --------------------------------------------------------------------------- #
def test_priorities_locks_navigation_and_lab_apply_still_work(monkeypatch):
    at = start_app(monkeypatch, live=False)
    click(at, "Load sample route")
    stops = list(at.session_state["stops"])
    at.toggle(key="return_to_start_toggle").set_value(True)
    at.run()
    at.checkbox(key=f"lock_{stops[0].id}").check()
    at.run()
    at.segmented_control(key=f"priority_{stops[-1].id}").set_value("Urgent")
    at.run()
    click(at, "✨ Optimize route")
    new = at.session_state["stops"]
    assert new[0].id == stops[0].id and new[0].locked  # locked stop stayed first
    assert new[1].id == stops[-1].id and new[1].priority == "Urgent"  # urgent takes the first free slot

    nav = [b.proto.url for b in at.get("link_button")]
    assert nav and nav[0].startswith("https://www.google.com/maps/dir/?api=1&destination=")

    at.switch_page(LAB).run()
    assert at.session_state["route_return_to_start"] is True  # survived the page switch
    at.radio(key="lab_source").set_value("My current route")
    at.run()
    click(at, "▶ Run comparison")
    before = [s.id for s in at.session_state["stops"]]
    lab = at.session_state["lab"]
    exact = next(r for r in lab["results"] if r.approach.key == "exact")
    at.button(key="apply_exact").click()
    at.run()
    assert [s.id for s in at.session_state["stops"]] == [lab["stops"][i].id for i in exact.order]
    click(at, "↩️ Undo last Apply")
    assert [s.id for s in at.session_state["stops"]] == before
