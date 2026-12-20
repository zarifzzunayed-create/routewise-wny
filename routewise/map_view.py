"""Builds the route map (Leaflet via folium) with numbered pins and a route line.

To switch map libraries later, only this file and the `show_map` call in app.py
need to change.
"""
from __future__ import annotations

import html

import folium

from .models import Location, Stop
from .routing import RouteResult

BUFFALO_CENTER = (42.8864, -78.8784)

PRIORITY_COLORS = {"Normal": "#2563eb", "High": "#ea580c", "Urgent": "#dc2626"}
DELIVERED_COLOR = "#9ca3af"
NEXT_RING_COLOR = "#facc15"
START_COLOR = "#111827"


def _pin(text: str, background: str, border: str, size: int) -> folium.DivIcon:
    style = (
        f"background:{background};color:#fff;border:3px solid {border};border-radius:50%;"
        f"width:{size}px;height:{size}px;display:flex;align-items:center;justify-content:center;"
        "font:700 14px/1 system-ui,sans-serif;box-shadow:0 1px 4px rgba(0,0,0,.45);"
    )
    return folium.DivIcon(
        html=f'<div style="{style}">{html.escape(text)}</div>',
        icon_size=(size, size),
        icon_anchor=(size // 2, size // 2),
    )


def _add_route_label(fmap: folium.Map, route: RouteResult) -> None:
    """A small label on the map saying whether the line follows roads."""
    if route.is_road_route:
        text, color = f"Road route · {route.source}", "#166534"
    else:
        text, color = "Approximate preview · straight lines, not roads", "#92400e"
    style = (
        "position:absolute;top:10px;right:10px;z-index:1000;background:rgba(255,255,255,.92);"
        f"color:{color};border:1px solid {color};border-radius:6px;padding:3px 8px;"
        "font:600 12px/1.3 system-ui,sans-serif;box-shadow:0 1px 3px rgba(0,0,0,.25);pointer-events:none;"
    )
    fmap.get_root().html.add_child(folium.Element(f'<div style="{style}">{html.escape(text)}</div>'))


def build_map(
    start: Location | None,
    stops: list[Stop],
    route: RouteResult | None,
    next_index: int | None,
) -> folium.Map:
    all_points = ([start.coords] if start else []) + [stop.location.coords for stop in stops]
    center = all_points[0] if all_points else BUFFALO_CENTER
    zoom = 14 if len(all_points) == 1 else 11
    fmap = folium.Map(location=center, zoom_start=zoom, tiles="OpenStreetMap", control_scale=True)

    # Route line first, so pins draw on top of it.
    # Solid = road geometry from a routing service. Dashed = straight lines (approximate preview).
    if route and len(route.geometry) >= 2:
        folium.PolyLine(
            route.geometry,
            color="#2563eb",
            weight=5,
            opacity=0.75,
            dash_array=None if route.is_road_route else "8 10",
            tooltip="Road route" if route.is_road_route else "Approximate preview: straight lines, not roads",
        ).add_to(fmap)
        _add_route_label(fmap, route)

    if start:
        folium.Marker(
            start.coords,
            icon=_pin("S", START_COLOR, "#ffffff", 30),
            tooltip=html.escape(f"Start: {start.label}"),
        ).add_to(fmap)

    for index, stop in enumerate(stops):
        number = index + 1
        is_next = index == next_index
        if stop.delivered:
            background, label, status = DELIVERED_COLOR, "✓", "Delivered"
        else:
            background, label, status = PRIORITY_COLORS.get(stop.priority, "#2563eb"), str(number), "Pending"
        border = NEXT_RING_COLOR if is_next else "#ffffff"
        size = 36 if is_next else 30
        lock = " · locked" if stop.locked else ""
        popup = (
            f"<b>Stop {number}{' (next)' if is_next else ''}</b><br>"
            f"{html.escape(stop.location.label)}<br>"
            f"{html.escape(stop.priority)} priority · {status}{lock}"
        )
        folium.Marker(
            stop.location.coords,
            icon=_pin(label, background, border, size),
            tooltip=html.escape(f"{number}. {stop.location.label}"),
            popup=folium.Popup(popup, max_width=260),
            z_index_offset=1000 if is_next else 0,
        ).add_to(fmap)

    if len(all_points) >= 2:
        fmap.fit_bounds(all_points, padding=(30, 30))
    return fmap
