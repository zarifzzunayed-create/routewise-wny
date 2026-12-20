"""Builds the route map (Leaflet via folium) with numbered pins and a route line.

Pins use the same colors as the number chips in the stop list (routewise/theme.py).

Light and dark: the map is drawn inside an iframe, which can't see Streamlit's
theme directly. A small script in the map reads the page's data-rw-theme flag
(set by routewise/ui/assets/theme_bridge.js) and marks the map. In dark mode a
CSS filter darkens only the OpenStreetMap tiles (pins, route line and labels
keep their colors). No extra tile service or key is needed. Outside the app,
or if the flag is missing, the map stays light.
"""
from __future__ import annotations

import html

import folium

from .models import Location, Stop
from .routing import RouteResult
from .theme import DARK, LIGHT, PIN_COLORS, ROUTE_LINE

BUFFALO_CENTER = (42.8864, -78.8784)



def _pin(text: str, background: str, size: int, ring: str | None = None, square: bool = False) -> folium.DivIcon:
    ring_css = f"box-shadow:0 0 0 3px #fff,0 0 0 6px {ring},0 1px 4px rgba(0,0,0,.4);" if ring else \
        "box-shadow:0 1px 3px rgba(0,0,0,.45);"
    style = (
        f"background:{background};color:#fff;border:2px solid #fff;border-radius:{'6px' if square else '50%'};"
        f"width:{size}px;height:{size}px;display:flex;align-items:center;justify-content:center;"
        f"font:700 {14 if size < 34 else 15}px/1 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;{ring_css}"
    )
    return folium.DivIcon(
        html=f'<div style="{style}">{html.escape(text)}</div>',
        icon_size=(size, size),
        icon_anchor=(size // 2, size // 2),
    )


def _theme_script(line: folium.PolyLine | None) -> str:
    """Follow the app theme: mark the map document and recolor the route line."""
    line_name = line.get_name() if line else ""
    recolor = (f"{line_name}.setStyle({{color: mode === 'dark' ? '{ROUTE_LINE['dark']}' : '{ROUTE_LINE['light']}'}});"
               if line else "")
    # Runs after folium's own script (setTimeout), when the route line exists.
    return f"""
    setTimeout(function() {{
      var current = null;
      function pageTheme() {{
        try {{ return window.parent.document.documentElement.dataset.rwTheme === 'dark' ? 'dark' : 'light'; }}
        catch (e) {{ return 'light'; }}
      }}
      function apply() {{
        var mode = pageTheme();
        if (mode === current) return;
        current = mode;
        document.documentElement.dataset.theme = mode;
        {recolor}
      }}
      apply();
      setInterval(apply, 400);
    }}, 0);
    """


def _styles() -> str:
    return f"""
    <style>
      html, body {{ background: {LIGHT.surface_alt}; }}
      /* Calmer OpenStreetMap colors in light mode; dark mode inverts only the tiles. */
      .leaflet-tile-pane {{ filter: saturate(0.7) contrast(0.95); }}
      html[data-theme="dark"] .leaflet-tile-pane {{
        filter: invert(1) hue-rotate(180deg) saturate(0.45) brightness(0.92) contrast(0.88);
      }}
      html[data-theme="dark"], html[data-theme="dark"] body {{ background: {DARK.background}; }}
      .rw-map-label {{
        position:absolute; top:10px; right:10px; z-index:1000; pointer-events:none;
        max-width:calc(100% - 70px); white-space:nowrap; overflow:hidden; text-overflow:ellipsis;
        background:{LIGHT.surface}; color:{LIGHT.text}; border:1px solid {LIGHT.border};
        border-radius:4px; padding:4px 8px; font:600 12px/1.3 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
        box-shadow:0 1px 2px rgba(0,0,0,.15);
      }}
      .rw-map-label b {{ color:{LIGHT.primary}; }}
      .rw-map-label.is-preview b {{ color:{LIGHT.warning}; }}
      html[data-theme="dark"] .rw-map-label {{ background:{DARK.surface}; color:{DARK.text}; border-color:{DARK.border}; }}
      html[data-theme="dark"] .rw-map-label b {{ color:{DARK.primary}; }}
      html[data-theme="dark"] .rw-map-label.is-preview b {{ color:{DARK.warning}; }}
      html[data-theme="dark"] .leaflet-bar a, html[data-theme="dark"] .leaflet-popup-content-wrapper,
      html[data-theme="dark"] .leaflet-popup-tip, html[data-theme="dark"] .leaflet-tooltip {{
        background:{DARK.surface}; color:{DARK.text}; border-color:{DARK.border};
      }}
      html[data-theme="dark"] .leaflet-control-attribution {{ background:rgba(34,43,48,.85); color:{DARK.text_muted}; }}
      html[data-theme="dark"] .leaflet-control-attribution a {{ color:{DARK.primary}; }}
      html[data-theme="dark"] .leaflet-control-scale-line {{ background:rgba(34,43,48,.8); color:{DARK.text}; border-color:{DARK.text_muted}; }}
      .leaflet-bar a {{ width:34px !important; height:34px !important; line-height:34px !important; }}
      .leaflet-popup-content-wrapper, .leaflet-bar, .leaflet-bar a {{ border-radius:4px !important; }}
    </style>
    """


def _add_route_label(fmap: folium.Map, route: RouteResult) -> None:
    """A small label on the map saying whether the line follows roads."""
    if route.is_road_route:
        text, css = f"<b>Road route</b> · {html.escape(route.source)}", "rw-map-label"
    else:
        text, css = "<b>Approximate preview</b> · not roads", "rw-map-label is-preview"
    fmap.get_root().html.add_child(folium.Element(f'<div class="{css}">{text}</div>'))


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
    fmap.get_root().header.add_child(folium.Element(_styles()))

    # Route line first, so pins draw on top of it.
    # Solid = road geometry from a routing service. Dashed = straight lines (approximate preview).
    line = None
    if route and len(route.geometry) >= 2:
        line = folium.PolyLine(
            route.geometry,
            color=ROUTE_LINE["light"],
            weight=5,
            opacity=0.85,
            dash_array=None if route.is_road_route else "8 10",
            tooltip="Road route" if route.is_road_route else "Approximate preview: straight lines, not roads",
        )
        line.add_to(fmap)
        _add_route_label(fmap, route)

    if start:
        folium.Marker(
            start.coords,
            icon=_pin("S", PIN_COLORS["start"], 30, square=True),
            tooltip=html.escape(f"Start: {start.label}"),
        ).add_to(fmap)

    for index, stop in enumerate(stops):
        number = index + 1
        is_next = index == next_index
        if stop.delivered:
            background, label, status = PIN_COLORS["delivered"], "✓", "Delivered"
        else:
            background, label, status = PIN_COLORS.get(stop.priority, PIN_COLORS["Normal"]), str(number), "Pending"
        lock = " · locked" if stop.locked else ""
        popup = (
            f"<b>Stop {number}{' (next)' if is_next else ''}</b><br>"
            f"{html.escape(stop.location.label)}<br>"
            f"{html.escape(stop.priority)} priority · {status}{lock}"
        )
        folium.Marker(
            stop.location.coords,
            icon=_pin(label, background, 34 if is_next else 30, ring=PIN_COLORS["next_ring"] if is_next else None),
            tooltip=html.escape(f"{number}. {stop.location.label}" + (" (next)" if is_next else "")),
            popup=folium.Popup(popup, max_width=260),
            z_index_offset=1000 if is_next else 0,
        ).add_to(fmap)

    if len(all_points) >= 2:
        fmap.fit_bounds(all_points, padding=(30, 30))
    fmap.get_root().script.add_child(folium.Element(_theme_script(line)))
    return fmap
