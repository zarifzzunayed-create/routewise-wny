"""End-to-end checks of the real Streamlit pages, including a SIMULATED OpenRouteService.

No API key or network is used: `requests.post` is replaced by FakeORS, which can
pretend some roads don't exist. Streamlit's AppTest runs the actual app scripts.
(AppTest doesn't run JavaScript, so the theme switch itself is checked in a browser;
tests/test_theme.py checks the theme files.)
"""
import re
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from routewise import routing
from routewise.routing import haversine_m
from routewise.sample_data import sample_location

ROOT = Path(__file__).resolve().parent.parent
LAB = "app_pages/research_lab.py"
PLANNER = "app_pages/planner.py"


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


def ok(at):
    assert not at.exception, [e.value for e in at.exception]
    return at


def press(at, key):
    at.button(key=key).click()
    return ok(at.run())


def click(at, label, nth=0):
    [b for b in at.button if b.label == label][nth].click()
    return ok(at.run())


def load_sample(at):
    return press(at, "load_sample_sidebar")


def route(at):
    return at.session_state["route"]


def order_names(at):
    return [s.location.label for s in route(at).stops]


def page_text(at) -> str:
    """Every visible message: alerts, Markdown (including inside expanders) and captions."""
    parts = []
    for kind in ("success", "info", "warning", "error", "markdown", "caption"):
        parts += [str(element.value) for element in getattr(at, kind)]
    return " ".join(parts).replace("\\", "")


def map_html(at):
    return at.get("iframe")[0].proto.srcdoc


def add_stop(at, text):
    at.text_input(key="new_stop_input").input(text)
    return click(at, "Add stop")


def assert_no_placeholder_numbers(df):
    """No cell may show inf, nan or an absurd distance (a large placeholder leaking through)."""
    for value in df.astype(str).values.ravel():
        assert "inf" not in value.lower() and "nan" not in value.lower(), value
        for miles in re.findall(r"([\d,]+\.\d) mi", value):
            assert float(miles.replace(",", "")) < 1000, value


# --------------------------------------------------------------------------- #
# The full driver flow (preview mode, no key)
# --------------------------------------------------------------------------- #
def test_full_driver_flow(monkeypatch):
    # 1. No route: welcome state
    at = start_app(monkeypatch, live=False)
    assert "Plan your first route" in page_text(at)

    # 2. Sample route
    load_sample(at)
    assert len(route(at).stops) == 6 and route(at).mode == "plan"
    assert "Approximate preview" in map_html(at)
    assert at.metric[1].label == "Straight-line distance"  # labeled, never "driving distance"

    # 4. Add a stop
    add_stop(at, "Martin House")
    assert order_names(at)[-1] == "Martin House" and len(route(at).stops) == 7

    # 5-7. Edit a stop: address, priority, lock (one panel at a time)
    second = route(at).stops[1]
    press(at, f"edit_btn_{second.id}")
    assert at.session_state.editing_stop == second.id
    at.text_input(key=f"edit_{second.id}").input("Broadway Market")
    click(at, "Save address")
    assert route(at).stops[1].location.label == "Broadway Market"
    at.segmented_control(key=f"priority_{second.id}").set_value("Urgent")
    ok(at.run())
    last = route(at).stops[-1]
    assert route(at).stops[1].priority == "Urgent"
    press(at, f"done_{second.id}")
    press(at, f"edit_btn_{last.id}")
    at.toggle(key=f"lock_{last.id}").set_value(True)
    ok(at.run())
    press(at, f"done_{last.id}")
    assert route(at).stops[-1].locked and at.session_state.editing_stop is None

    # 8. Optimize: Urgent first, locked stop keeps its position, method explained, Undo offered
    press(at, "optimize")
    stops = route(at).stops
    assert stops[0].id == second.id and stops[-1].id == last.id
    assert "Exhaustive search" in page_text(at)
    assert at.session_state.undo and at.session_state.undo["kind"] == "order"

    # 9. Start deliveries
    press(at, "start_deliveries")
    assert route(at).mode == "deliver" and at.session_state.undo is None
    assert "Next stop · 1 of 7" in page_text(at)

    # 10. Mark delivered (with Undo)
    press(at, "mark_next_delivered")
    assert route(at).delivered_count == 1
    press(at, "undo_button")
    assert route(at).delivered_count == 0
    press(at, "mark_next_delivered")
    assert "Next stop · 2 of 7" in page_text(at)

    # 11. Navigate to the next stop: Google Maps with the stop's address
    navigate = at.get("link_button")[0].proto
    assert navigate.label == "Navigate"
    assert navigate.url.startswith("https://www.google.com/maps/dir/?api=1&destination=")

    # 12. Back to editing keeps everything
    press(at, "edit_route")
    assert route(at).mode == "plan" and route(at).delivered_count == 1 and route(at).stops[-1].locked

    # 13. Remove a stop, undo, remove again
    victim = route(at).stops[2]
    press(at, f"edit_btn_{victim.id}")
    press(at, f"remove_{victim.id}")
    assert route(at).find(victim.id) is None
    press(at, "undo_button")
    assert route(at).stops[2].id == victim.id
    press(at, f"edit_btn_{victim.id}")
    press(at, f"remove_{victim.id}")
    assert len(route(at).stops) == 6

    # 14-15. Research Lab on the current route; comparing doesn't change it
    at.switch_page(LAB)
    ok(at.run())
    before = route(at).order_ids()
    at.segmented_control(key="lab_source").set_value("My current route")
    ok(at.run())
    click(at, "Run comparison")
    assert route(at).order_ids() == before
    assert_no_placeholder_numbers(at.dataframe[0].value)

    # 16-17. Apply an eligible result, then undo it
    lab = at.session_state.lab
    exact = next(r for r in lab["results"] if r.approach.key == "exact")
    press(at, "apply_exact")
    assert route(at).order_ids() == [lab["stops"][i].id for i in exact.order]
    click(at, "Undo last Apply")
    assert route(at).order_ids() == before

    # 18. Back to the planner: route and settings intact
    at.switch_page(PLANNER)
    ok(at.run())
    assert route(at).order_ids() == before and route(at).delivered_count == 1

    # 19-20. Clear the route (confirmed), then the empty stop list; the start stays
    press(at, "confirm_clear")
    assert route(at).stops == [] and route(at).start is not None
    assert "No stops yet" in page_text(at)
    press(at, "undo_button")  # clearing can be undone too
    assert len(route(at).stops) == 6


def test_settings_survive_page_switches(monkeypatch):
    at = start_app(monkeypatch, live=False)
    load_sample(at)
    at.toggle(key="return_to_start_toggle").set_value(True)
    ok(at.run())
    at.segmented_control(key="planner_view_widget").set_value("Map")
    ok(at.run())
    at.switch_page(LAB)
    ok(at.run())
    at.toggle(key="lab_respect_fixed").set_value(False)
    ok(at.run())
    at.switch_page(PLANNER)
    ok(at.run())
    assert route(at).return_to_start is True
    assert at.toggle(key="return_to_start_toggle").value is True
    assert at.session_state.planner_view == "Map"
    at.switch_page(LAB)
    ok(at.run())
    assert at.toggle(key="lab_respect_fixed").value is False


def test_completion_state(monkeypatch):
    at = start_app(monkeypatch, live=False)
    load_sample(at)
    press(at, "start_deliveries")
    for _ in range(len(route(at).stops)):
        press(at, "mark_next_delivered")
    assert route(at).is_complete
    assert "All 6 stops delivered" in page_text(at)
    press(at, "new_route")
    assert route(at).stops == [] and route(at).mode == "plan"


def test_heuristic_is_labeled_not_guaranteed(monkeypatch):
    at = start_app(monkeypatch, live=False)
    load_sample(at)
    for name in ["Martin House", "Larkin Square", "Shea's Buffalo Theatre", "Buffalo Zoo"]:
        add_stop(at, name)
    assert len(route(at).stops) == 10  # 10 Normal stops: 3.6 million orders -> heuristic
    press(at, "optimize")
    text = page_text(at)
    assert "Heuristic search" in text and "not guaranteed" in text
    assert "lowest-cost order under those rules" not in text


# --------------------------------------------------------------------------- #
# Simulated road network with missing connections
# --------------------------------------------------------------------------- #
def test_road_route_summary_and_driving_time(monkeypatch, fake_ors):
    at = start_app(monkeypatch, live=True)
    load_sample(at)
    assert "<b>Road route</b> · OpenRouteService" in map_html(at)
    labels = [m.label for m in at.metric]
    assert "Planned distance" in labels and "Driving time" in labels


def test_optimizer_avoids_a_missing_road(monkeypatch, fake_ors):
    at = start_app(monkeypatch, live=True)
    load_sample(at)
    # The obvious neighbours Canalside <-> Larkin Square have no road between them.
    fake_ors.blocked.add(frozenset((lonlat("Canalside"), lonlat("Larkin Square"))))
    press(at, "optimize")
    assert not at.error
    names = order_names(at)
    pairs = set(zip(names, names[1:]))
    assert ("Canalside", "Larkin Square") not in pairs and ("Larkin Square", "Canalside") not in pairs
    assert "<b>Road route</b> · OpenRouteService" in map_html(at)


def test_unreachable_stop_is_explained_and_order_kept(monkeypatch, fake_ors):
    fake_ors.isolated.add(lonlat("Broadway Market"))  # set before the first request (routes are cached)
    at = start_app(monkeypatch, live=True)
    load_sample(at)
    before = order_names(at)

    # Planner map: the road request fails -> labeled preview, the failure is visible, no stale road line.
    html = map_html(at)
    assert "<b>Approximate preview</b>" in html and "<b>Road route</b>" not in html
    assert any("Road route unavailable" in w.value for w in at.warning)
    assert "no drivable road route" in page_text(at)  # the reason, in the details

    press(at, "optimize")
    assert any("No drivable route found" in e.value for e in at.error)
    text = page_text(at)
    assert "Broadway Market" in text and "Your stop order was not changed" in text
    assert order_names(at) == before


def test_lab_never_shows_placeholder_numbers_for_unreachable(monkeypatch, fake_ors):
    at = start_app(monkeypatch, live=True)
    load_sample(at)
    fake_ors.isolated.add(lonlat("Broadway Market"))
    at.switch_page(LAB)
    ok(at.run())
    at.segmented_control(key="lab_source").set_value("My current route")
    ok(at.run())
    click(at, "Run comparison")

    df = at.dataframe[0].value
    assert_no_placeholder_numbers(df)
    assert all("no road" in str(v) or "no drivable" in str(v) for v in df.iloc[:, 1])
    assert all(str(v).startswith("—") for v in df["Driving time"])
    assert any("None of these orders can be driven" in e.value for e in at.error)
    assert any("No drivable road connection" in w.value and "Broadway Market" in w.value for w in at.warning)
    assert all(b.disabled for b in at.button if b.label == "Apply this order to my route")


def test_lab_marks_only_the_orders_that_use_a_missing_road(monkeypatch, fake_ors):
    at = start_app(monkeypatch, live=True)
    load_sample(at)
    stops = route(at).stops
    # The current (entry) order drives stop 1 -> stop 2; remove that road.
    fake_ors.blocked.add(frozenset((lonlat(stops[0].location.label), lonlat(stops[1].location.label))))
    at.switch_page(LAB)
    ok(at.run())
    at.segmented_control(key="lab_source").set_value("My current route")
    ok(at.run())
    click(at, "Run comparison")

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
