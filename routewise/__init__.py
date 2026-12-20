"""RouteWise WNY helper package.

Each module does one job, so you can swap pieces out later:

Route logic (plain Python, no Streamlit):
- models.py        -> the data shapes (Stop, Location) and constants
- route_session.py -> the driver's route and every edit; planning vs. delivering
- planning.py      -> runs the optimizer on a route and describes the outcome
- delivery.py      -> progress and what's left on the plan
- optimizer.py     -> decides an efficient stop order (held_karp.py: exact search)
- reachability.py  -> connections with no road (stored as inf) and how to explain them
- stops.py         -> simple list operations (move up/down, reset, ...)
- research/        -> Research Lab algorithms and metrics

Services:
- config.py        -> reads optional settings / API keys from environment variables
- geocoding.py     -> turns typed addresses into map coordinates
- routing.py       -> distances, travel times and the line drawn on the map
- navigation.py    -> links that open a navigation app
- sample_data.py   -> sample Western New York places for preview mode

Look and Streamlit glue:
- theme.py         -> design tokens (colors, type); writes .streamlit/config.toml
- map_view.py      -> builds the map with numbered pins (light and dark)
- formatting.py    -> turns meters/seconds into "2.4 mi" / "12 min"
- ui_services.py   -> Streamlit session state, cached services, notices
- ui/              -> reusable Streamlit pieces and the stylesheet

See docs/ARCHITECTURE.md for how these layers fit together.
"""
