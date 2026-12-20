# RouteWise WNY

A simple web app for food delivery drivers in Western New York. Plan a route
with up to **10 stops**, optimize the order, track deliveries, and open the
next stop in your navigation app.

Built with Python and [Streamlit](https://streamlit.io). It runs locally and
works on a phone screen as well as a desktop.

## Features

- **Start location** plus up to 10 delivery addresses. You can add, edit, or remove them.
- **Map** with numbered pins in delivery order and a route line. The next stop has a yellow ring.
- **Optimize route**: Urgent stops go first, then High, then Normal. Within each group, the app finds the shortest order.
- **Priority** for each stop: Normal / High / Urgent.
- **Lock** a stop to keep it in its current position when you optimize.
- **Reorder by hand** with ⬆️ / ⬇️ buttons. Locked stops don't move, and other stops hop over them.
- **Reset priorities** sets every stop back to Normal. **Restore entry order** puts stops back in the order you added them.
- **Delivered** checkbox on each stop, a progress bar, and a "Next stop" card with **Mark delivered**.
- **Navigate to next stop** opens Google Maps (or Apple Maps / Waze). There's also a link that sends all remaining stops to Google Maps at once.
- **Total distance and driving time** when a routing service is configured. In preview mode you see straight-line distances, clearly labeled.
- Optional **Return to start at the end**.
- **Research Lab** page: compare route algorithms on a sample scenario or your
  own route without changing it (see [Research Lab](#research-lab)).

## Run it

You need **Python 3.10 or newer** ([python.org/downloads](https://www.python.org/downloads/)).
On Windows, tick **"Add python.exe to PATH"** during install.

```powershell
cd C:\path\to\route
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

(macOS/Linux: `source .venv/bin/activate` instead of the `Activate.ps1` line.)

Your browser opens at <http://localhost:8501>. To try the app on your phone,
connect it to the same Wi-Fi and open the "Network URL" Streamlit prints.

**Quick tour:** open the sidebar (☰ on phones) and click **Load sample route**.
Then press **✨ Optimize route**, set a stop to Urgent, lock a stop, and
mark a stop delivered.

### Run the tests

```powershell
pip install -r requirements-dev.txt
pytest
```

## Preview mode vs. live services

With no settings, the app runs in **preview mode** and says so at the top of the page:

| Part | Preview mode (no key) | With `ORS_API_KEY` |
|---|---|---|
| Address lookup | Matches a small built-in list of **sample** Buffalo landmarks (approximate locations). You can also type coordinates like `42.8864, -78.8784`. | Real lookup by OpenRouteService |
| Route line | Dashed **straight lines** between stops, labeled "Approximate preview" | Solid line following roads (falls back to the labeled preview if a request fails) |
| Distance | "Straight-line distance ≈ …" (real roads are longer) | Road distance |
| Driving time | Not shown | Estimated driving time |
| Optimizing | Based on straight-line distance | Based on real driving times |

Each stop shows where its location came from, for example "Sample location
(approximate, demo only)" or "Matched by OpenRouteService". The app never says an
address was verified. Check that a match looks right before driving.

Navigation links send the **address text** to Google Maps / Apple Maps / Waze,
which do their own lookup. That means navigation still works properly in preview mode.

## Configure optional services

Settings are read from **environment variables**. The easiest way is a `.env` file:

1. Copy `.env.example` to `.env` (it's already in `.gitignore`, so it won't be committed).
2. Fill in the values you need.
3. Restart the app (stop with Ctrl+C, then run `streamlit run app.py` again).

Never put API keys in the code.

### OpenRouteService (recommended, free tier)

One key turns on address lookup, road routes, distances and driving times.

1. Sign up at <https://openrouteservice.org/dev/#/signup> and create a token.
2. In `.env`, set `ORS_API_KEY=your-token-here`.

The free tier has daily limits (roughly 2,000 route requests, 500 time-matrix
requests and 1,000 address lookups per day), which is plenty for one driver.
The app caches results for an hour to save requests.

If a routing request fails (network, limit reached, or an address too far from
a road), the app shows a warning and falls back to straight lines. It does not
quietly present those as road data. See [Planner map: road route or approximation](#planner-map-road-route-or-approximation).

## Planner map: road route or approximation

The planner map always draws the route for the **current stop order**,
including the drive back to the start when "Return to start at the end" is on.
What the line means depends on whether road data is available. The map shows
a label in its corner, and a status message sits above the route summary.

| Situation | Map line | Map label | Distance / time shown |
|---|---|---|---|
| `ORS_API_KEY` set and the request worked | **Solid line that follows roads** (OpenRouteService directions) | "Road route · OpenRouteService" | Road distance and driving time (no live traffic) |
| No API key (preview mode) | **Dashed straight lines** between stops | "Approximate preview · straight lines, not roads" | "≈ straight-line" distance; no driving time |
| Key set, but the request failed | **Dashed straight lines** | "Approximate preview · straight lines, not roads" | "≈ straight-line" distance; no driving time, plus a warning with the reason |

How it stays current:

- **Changes are picked up right away.** Each road route is requested and
  cached for its exact list of coordinates. Changing the start, adding,
  editing or removing a stop, reordering, optimizing, or toggling "Return to
  start" sends a new request. Repeating an unchanged route reuses the cached
  answer (kept for up to an hour).
- **No stale lines.** If a request fails, the map never reuses an older road
  line. It switches to the straight-line preview and explains why, for
  example "OpenRouteService rejected the API key", "daily quota reached", or
  "a location is too far from a drivable road".
- **Retry after a failure.** The app waits about 60 seconds before asking
  again for that same route, so every click doesn't wait on a broken
  service. Press **🔄 Retry road route** to try right away. A *changed*
  route is always requested immediately.
- **The key stays out of sight.** It's read only from the environment or `.env`
  and sent to OpenRouteService in a request header. It's never shown in the
  app or included in error messages.

Marking stops delivered doesn't change the line. The route still covers every
stop in order, delivered ones included. The pins show which stops are done (grey ✓)
and which one is next (yellow ring).

### OpenStreetMap Nominatim (free address lookup, no key)

To get real address lookup without any key:

```
ROUTEWISE_GEOCODER=nominatim
NOMINATIM_USER_AGENT=RouteWise-WNY/0.1 (your-contact@example.com)
```

Nominatim allows at most 1 request per second, and its
[usage policy](https://operations.osmfoundation.org/policies/nominatim/) asks
apps to identify themselves. Routing stays straight-line unless you also set `ORS_API_KEY`.

### All settings

| Variable | Values | Default |
|---|---|---|
| `ORS_API_KEY` | your OpenRouteService token | empty |
| `ROUTEWISE_GEOCODER` | `auto`, `sample`, `openrouteservice`, `nominatim` | `auto` (ORS if key set, else sample) |
| `ROUTEWISE_ROUTER` | `auto`, `straight_line`, `openrouteservice` | `auto` (ORS if key set, else straight line) |
| `NOMINATIM_USER_AGENT` | text identifying your app | `RouteWise-WNY/0.1 (local MVP)` |

## How the optimizer works

[`routewise/optimizer.py`](routewise/optimizer.py):

1. **Locked** stops and **delivered** stops stay exactly where they are.
2. The other stops are grouped by priority. **Urgent** stops take the earliest
   open positions, then **High**, then **Normal**.
3. Inside each group the app looks for the order with the lowest total travel
   cost. For small cases it tries every order. For larger ones it starts with
   "nearest stop next" and then improves that with swaps and reversals
   (2-opt). The route starts at your start location and ends at the last stop,
   unless "Return to start" is on.

Priority wins over distance. An Urgent stop across town goes first, even if
that makes the whole route longer.

## Research Lab

Open **🧪 Research Lab** in the sidebar to compare route algorithms side by side.
Choose either the **built-in WNY sample scenario** or **your current route**.
The sample scenario has 10 Buffalo-area stops: 2 Urgent, 3 High and 5 Normal.
It works without any API key.

**Comparing never changes your active route.** The Lab works on a copy. To use
a result, press **Apply this order to my route** on that approach. Apply only
works when:

- the comparison was run on your current route, and
- your route hasn't changed since then.

**↩️ Undo last Apply** puts the old order back.

### Approaches compared

| Approach | What it does | Honors priorities? |
|---|---|---|
| Your current order | The route as it is now (only when comparing your route) | n/a |
| Original entry order | Stops in the order you typed them | No |
| Nearest next stop | Greedy: always drive to the closest unvisited stop | No |
| RouteWise priority-aware | The app's optimizer: Urgent → High → Normal, shortest within each group | **Yes** |
| Exact shortest distance | The provably shortest order, found with the **Held-Karp** algorithm | No. It optimizes distance only |

**Held-Karp** is a dynamic-programming algorithm. For each set of visited
stops and each possible last stop, it remembers the cheapest partial route,
then builds bigger sets from smaller ones. That takes about n² × 2ⁿ steps:
roughly 100,000 for 10 stops, compared with 3.6 million orders for brute force.
It runs in a few milliseconds to tens of milliseconds in pure Python
(see [`routewise/research/algorithms.py`](routewise/research/algorithms.py)).

### Fair comparison rules

- Every approach gets the **same start, stops and distance matrix**. All of
  them are scored on distance, including RouteWise's optimizer. Even with an
  API key configured, the Lab scores distance and not drive time, so the
  numbers are comparable.
- **Locked and delivered stops**: with "Keep locked and delivered stops in
  place" on (the default), *every* approach keeps them in their current
  positions and only reorders the other stops. Turn it off for a pure
  algorithm comparison in which all stops can move. Results from that mode
  can't be applied to your route, and the page says so.
- **Return to start**: when on, every approach includes the drive back.

### Measurements

- **Distance:** total along the sequence. Without a routing key it's a
  **straight-line approximation** and is labeled "≈ … straight-line", never
  as driving distance.
- **Driving time:** only with real road data (`ORS_API_KEY`), summed from
  OpenRouteService's travel-time matrix. Otherwise "—".
- **vs. shortest:** extra distance compared with the shortest result.
- **Priority violations:** the number of stop pairs where a lower-priority stop
  comes before a higher-priority one (Normal before High/Urgent, or High before
  Urgent). Delivered stops aren't counted.
- **Calc time:** the fastest of 3 runs of the algorithm on your computer. It
  doesn't include fetching distance data.

### Limitations

- Distances come from a matrix. With a key, road distances are
  OpenRouteService estimates without live traffic. Without one, straight lines
  underestimate real driving.
- With locked stops on, priority-aware can still show violations. Those come
  from a locked stop sitting ahead of a more urgent one, which you chose.
- Calc times are tiny at 10 stops and vary between computers and runs. Use them
  to compare approaches, not as benchmarks.
- The map preview connects stops with straight lines, not road paths.

## Project structure

```
app.py                  Entry point: page setup and navigation between pages
app_pages/
  planner.py            Route Planner page: layout, buttons, session state
  research_lab.py       Research Lab page: compare algorithms, apply a sequence
routewise/
  ui_services.py        Streamlit helpers shared by both pages (services, caching, state)
  research/             Research Lab logic (no Streamlit)
    problem.py          RouteProblem: the shared input for every algorithm
    algorithms.py       Entry order, nearest next stop, priority-aware, exact (Held-Karp)
    metrics.py          Distance/time totals, priority violations, timing
    compare.py          Runs all approaches on the same data
    scenarios.py        Built-in WNY sample scenario
  models.py             Stop and Location data, priorities, 10-stop limit
  config.py             Reads environment variables / .env
  geocoding.py          Address lookup: sample, OpenRouteService, Nominatim
  routing.py            Distances, times, route line: straight-line or OpenRouteService
  optimizer.py          Stop ordering (priorities + locks + shortest route)
  stops.py              Move up/down, restore order, reset priorities, next stop
  navigation.py         Google Maps / Apple Maps / Waze links
  map_view.py           Folium (Leaflet) map with numbered pins
  formatting.py         Miles and minutes
  sample_data.py        Sample WNY landmarks for preview mode
tests/                  pytest tests for the non-UI logic
.env.example            Template for optional settings
```

**Swapping services:** to add a geocoder or router (Google, Mapbox, OSRM…),
write a class with the same `name`, `is_live` and `lookup()` (geocoder) or
`matrix()` / `route()` (router) methods. Then return it from `get_geocoder()` /
`get_router()`. The map lives entirely in `map_view.py`.

## Limitations of this version

- **No saved data.** Stops live in the browser session. Refreshing the page or
  restarting the app clears them.
- **Sample mode only knows ~20 landmarks.** Other addresses need coordinates or a
  configured lookup service.
- **Straight-line mode gives no driving time**, and its distances are shorter than real roads.
- Driving times from OpenRouteService don't include live traffic or time spent at each stop.
- **Reordering uses ⬆️/⬇️ buttons, not drag and drop.** Drag and drop would need a
  third-party Streamlit component, and buttons are more reliable on phones.
- The "all remaining stops" Google Maps link includes at most 10 stops (a Google Maps URL limit).
- One driver, one route at a time. No accounts, dispatch, or customer messaging.
- The map needs an internet connection to load map tiles.
