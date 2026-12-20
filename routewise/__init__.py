"""RouteWise WNY helper package.

Each module does one job, so you can swap pieces out later:

- models.py      -> the data shapes (Stop, Location) and constants
- config.py      -> reads optional settings / API keys from environment variables
- sample_data.py -> sample Western New York places for preview mode
- geocoding.py   -> turns typed addresses into map coordinates
- routing.py     -> distances, travel times and the line drawn on the map
- optimizer.py   -> decides an efficient stop order
- stops.py       -> simple list operations (move up/down, reset, ...)
- navigation.py  -> links that open a navigation app
- map_view.py    -> builds the map with numbered pins
- formatting.py  -> turns meters/seconds into "2.4 mi" / "12 min"
"""
