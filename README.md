# RouteWise WNY

A simple web app for food delivery drivers in Western New York. Plan a route
with up to **10 stops**, optimize the order, track deliveries, and open the
next stop in your navigation app.

Built with Python and [Streamlit](https://streamlit.io). It runs locally and
works on a phone screen as well as a desktop.

## Features

- **One clear screen per job.** While *planning*, four steps guide you: set start → add stops → optimize → start deliveries. While *delivering*, the screen shows the next stop, a large **Navigate** button, **Mark delivered**, and your progress.
- **Start location** plus up to 10 delivery addresses.
- **Compact stop list.** Each stop shows its number, name, address and distance. **Edit** opens a panel to change the address, priority (Normal / High / Urgent), lock, delivered status and position, or to remove the stop.
- **Map and list side by side** on desktop; a **Stops / Map** switch on phones. Pins are numbered in order, colored by priority, with a ring on the next stop and ✓ on delivered ones.
- **Optimize route**: Urgent stops go first, then High, then Normal, then the lowest-cost order within those rules. The app says which search method it used and only calls the result the best order when it actually checked every allowed order (see [How the optimizer works](#how-the-optimizer-works)).
- **Undo** for optimizing, removing a stop, marking a stop delivered and clearing the route.
- **Route options**: return to start at the end, reset priorities, restore entry order, clear route (with a confirmation).
- **Navigate** opens Google Maps (or Apple Maps / Waze). One link sends all remaining stops to Google Maps.
- **Honest numbers.** Road distance and driving time only when a routing service provided them. In preview mode you see straight-line distances, clearly labeled, and no driving time.
- **Light, dark or system appearance**, chosen in the header (see [Appearance](#appearance-light-and-dark)).
- **Research Lab** page: compare route algorithms on a sample scenario or your own route without changing it (see [Research Lab](#research-lab)).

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

**Quick tour:** click **Load sample route** (on the welcome card, or in the
sidebar under ☰). Open a stop's **Edit** panel to make it Urgent or lock it,
press **Optimize route**, then **Start deliveries**, **Navigate** and
**Mark delivered**.

### Run the tests

```powershell
pip install -r requirements-dev.txt
pytest
```

## Using the planner

### Planning

The step bar at the top shows where you are: **Set start**, **Add stops**,
**Optimize**, **Start deliveries**. Optimizing is recommended but not
required: you can start deliveries in any order you like.

Each stop is one compact row. Press **Edit** to open its panel:

| In the Edit panel | What it does |
|---|---|
| Address + **Save address** | Looks the address up again. If nothing matches, the stop keeps its old location and you see "Check this address". |
| Priority | Normal / High / Urgent. Urgent stops go first when you optimize. |
| Lock position | Keeps the stop at its current position when optimizing. |
| Delivered | Marks the stop done (or pending again). |
| Move up / Move down | Reorders by hand. Locked stops don't move; other stops hop over them. |
| Remove stop | Removes it, with **Undo**. |
| Done | Closes the panel. Only one panel is open at a time. |

**Route options** (below the stop list) has *Return to start at the end*,
*Reset priorities*, *Restore entry order*, and *Clear route…*, which asks for
confirmation, keeps your start location, and can be undone.

### Delivering

**Start deliveries** switches to the delivery screen:

- **Next stop** card: name, address, priority, the distance from the previous stop, a large **Navigate** button and **Mark delivered** (with Undo).
- **Progress**: stops delivered, stops left, and what's left on the plan.
- **All stops**: done stops are greyed with ✓. A stop's **More** menu marks it delivered out of order, or pending again.
- When every stop is delivered, a **Route complete** card offers *Start a new route* or *Back to planning*.

**Edit route** goes back to planning without losing anything: delivered
stops stay delivered, priorities and locks stay, and delivered stops keep
their positions when you optimize again. Press **Start deliveries** to carry on
from the next pending stop.

### Summary numbers

| Number | Meaning |
|---|---|
| Stops left | Pending stops out of all stops |
| Planned distance | The whole route in its current order, from the routing service. In preview mode: **Straight-line distance ≈**. |
| Left on the plan | During deliveries: the legs that end at a stop not yet delivered (plus the drive back, if on). It assumes you follow the plan from the previous stop; the app doesn't know your live location. |
| Driving time / Driving time left | Only with real road data. Otherwise: "No driving time without road data." |

Stops delivered out of order are handled correctly: only legs *into* pending
stops count (an earlier version counted every leg after the first pending
stop, including legs into stops already delivered).

## Appearance: light and dark

Open **Appearance** in the page header and choose **Light**, **Dark** or
**System** (follows your device). The same choice is in Streamlit's **⋮** menu
under *Settings*; the two stay in sync.

How it works:

- The colors live in one place, [`routewise/theme.py`](routewise/theme.py).
  `python -m routewise.theme` writes them to `.streamlit/config.toml` as
  Streamlit's native light and dark themes, so every built-in widget
  (buttons, inputs, tables, menus) is themed by Streamlit itself. A test
  checks that the file matches the tokens.
- RouteWise's own pieces (cards, stop rows, step bar, map pins and labels)
  use CSS variables from the same tokens, switched by a small script that
  follows Streamlit's active theme.
- The map darkens its OpenStreetMap tiles with a filter in dark mode and
  recolors its labels, controls and route line.

**Honest limitations:**

- The choice is remembered **per browser** (Streamlit stores it in the
  browser's local storage), so it survives reloads, page changes and app
  restarts, but not a different browser or device. It is also stored per
  URL path, so it is shared between the two pages but not with another
  address for the same app.
- The in-app buttons work by operating Streamlit's own theme menu. If a
  future Streamlit version changes that menu, the header shows a note and the
  **⋮ → Settings** menu still works. Keep `toolbarMode` other than
  `"minimal"` in the config, or the menu (and the choice) disappears.
- Dark map tiles are inverted light tiles, so colors are approximate (water
  and parks keep their hue, but shades differ from a purpose-made dark map).
- On first load the page may flash the light theme for a moment before your
  saved choice applies.

## Preview mode vs. live services

With no settings, the app runs in **preview mode** and says so at the top of the page:

| Part | Preview mode (no key) | With `ORS_API_KEY` |
|---|---|---|
| Address lookup | Matches a small built-in list of **sample** Buffalo landmarks (approximate locations). You can also type coordinates like `42.8864, -78.8784`. | Real lookup by OpenRouteService |
| Route line | Dashed **straight lines** between stops, labeled "Approximate preview" | Solid line following roads (falls back to the labeled preview if a request fails) |
| Distance | "Straight-line distance ≈ …" (real roads are longer) | Road distance |
| Driving time | Not shown | Estimated driving time |
| Optimizing | Based on straight-line distance | Based on real driving times; connections with no road are avoided |

Each stop's Edit panel shows where its location came from, for example "Sample location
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

If a routing request fails (network, limit reached, an address too far from
a road, or no road connection between two stops), the app shows a warning and
falls back to the labeled straight-line preview. It does not quietly present
those as road data. See [Planner map: road route or approximation](#planner-map-road-route-or-approximation)
and [When there's no road between two stops](#when-theres-no-road-between-two-stops).

## Planner map: road route or approximation

The planner map always draws the route for the **current stop order**,
including the drive back to the start when "Return to start at the end" is on.
What the line means depends on whether road data is available. The map shows
a label in its corner, and a short status line sits above the map: **Road
route**, **Approximate preview**, or **Road route unavailable** (with the
reason and a retry button under *Details and retry*).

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
  example "OpenRouteService rejected the API key", "daily quota reached",
  "a location is too far from a drivable road", or "found no drivable road
  route between some of these stops".
- **Retry after a failure.** The app waits about 60 seconds before asking
  again for that same route, so every click doesn't wait on a broken
  service. Press **Retry road route** (under *Details and retry*) to try right away. A *changed*
  route is always requested immediately.
- **The key stays out of sight.** It's read only from the environment or `.env`
  and sent to OpenRouteService in a request header. It's never shown in the
  app or included in error messages.

Marking stops delivered doesn't change the line. The route still covers every
stop in order, delivered ones included. The pins show which stops are done (grey ✓)
and which one is next (teal ring).

Map tiles come from OpenStreetMap (the free CARTO basemaps used earlier now
require an API key).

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
3. Within those rules the app looks for the order with the lowest total travel
   cost: driving time with an OpenRouteService key, straight-line distance
   without one. The route starts at your start location and ends at the last
   stop, unless "Return to start" is on.

Priority wins over distance. An Urgent stop across town goes first, even if
that makes the whole route longer.

**Which search method runs.** After you press Optimize, the message says which
one was used:

| Method | When | Is the result the best order? |
|---|---|---|
| **Exhaustive search** | The priorities and locks leave at most 40,320 possible orders (for example up to 8 stops of the same priority, or 10 stops split across priorities like 2 Urgent / 3 High / 5 Normal) | **Yes.** Every allowed order is checked, so it's the lowest-cost order under your rules (for the data used). |
| **Heuristic search** | More orders than that (for example 9 or 10 stops that all have the same priority) | **Not guaranteed.** It starts with "nearest stop next", then keeps swapping stops and reversing stretches (2-opt) while that helps. Usually close to the best, but it may miss a shorter order. |
| **Exact search (Held-Karp)** | Only when the heuristic's result would use a connection with no road | **Yes**, among drivable orders that follow your rules. |

"Best" always means best *for the numbers the app has*: straight-line
distances in preview mode and OpenRouteService estimates (no live traffic)
with a key.

### When there's no road between two stops

OpenRouteService reports some pairs of points as unreachable by road, for
example a pin on an island, inside a closed area, or on the wrong side of a
limited-access road. The app never turns such a pair into a number:

- The pair is marked as **unreachable** (internally `inf`, see
  [`routewise/reachability.py`](routewise/reachability.py)). If either the
  distance or the time for a pair is missing, the pair counts as unreachable.
- **The optimizer avoids unreachable connections** whenever any order that
  follows your priorities and locks can be driven.
- **If no drivable order exists**, the stop order is left unchanged and an
  error explains which stops have no road connection. It also says whether
  changing priorities or unlocking stops would help, or whether no order
  could work at all (then check the address, or remove that stop).
- The **planner map** falls back to the labeled straight-line preview with the
  reason when OpenRouteService can't find a road route for the current order.
- The **Research Lab** shows "not drivable" instead of a distance or time for
  any order that uses such a connection, marks those legs with ⛔, and
  disables **Apply** for them.

## Research Lab

Open **Research Lab** in the sidebar to compare route algorithms side by side.
A summary at the top shows the shortest drivable result, the priority-aware result and how
many priority rules the pure shortest route breaks. On phones the results table is replaced by
one card per approach.
Choose either the **built-in WNY sample scenario** or **your current route**.
The sample scenario has 10 Buffalo-area stops: 2 Urgent, 3 High and 5 Normal.
It works without any API key.

**Comparing never changes your active route.** The Lab works on a copy. To use
a result, press **Apply this order to my route** on that approach. Apply only
works when:

- the comparison was run on your current route, and
- your route hasn't changed since then.

**Undo last Apply** puts the old order back. After an Apply, the results are kept for
reference but can't be applied again until you run a new comparison.

### Approaches compared

| Approach | What it does | Honors priorities? |
|---|---|---|
| Your current order | The route as it is now (only when comparing your route) | n/a |
| Original entry order | Stops in the order you typed them | No |
| Nearest next stop | Greedy: always drive to the closest unvisited stop | No |
| RouteWise priority-aware | The app's optimizer: Urgent → High → Normal, lowest distance within those rules. Exhaustive search for smaller cases, heuristic for larger ones; the **Method** column says which ran | **Yes** |
| Exact shortest distance | The provably shortest drivable order, found with the **Held-Karp** algorithm | No. It optimizes distance only |

The **Method** column in the results table says how each order was found.
Only an *exhaustive* or *exact* method guarantees the lowest cost for what that
approach optimizes. *Greedy* (nearest next stop) and *heuristic* results may
not be the shortest.

**Held-Karp** is a dynamic-programming algorithm. For each set of visited
stops and each possible last stop, it remembers the cheapest partial route,
then builds bigger sets from smaller ones. That takes about n² × 2ⁿ steps:
roughly 100,000 for 10 stops, compared with 3.6 million orders for brute force.
It runs in a few milliseconds to tens of milliseconds in pure Python
(see [`routewise/held_karp.py`](routewise/held_karp.py)). Connections with no
road are skipped, so it either finds the shortest drivable order or proves
there isn't one. The planner's optimizer uses the same code as its fallback.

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

- **Distance:** total along the sequence. With `ORS_API_KEY` it's road
  distance from OpenRouteService's matrix. Without a key it's a
  **straight-line approximation**, shown with "≈" in a column called
  "Straight-line distance (≈)", never as driving distance. An order that uses
  a connection with no road shows **"not drivable"** instead of a number.
- **Driving time:** only with real road data (`ORS_API_KEY`), summed from
  OpenRouteService's travel-time matrix. Otherwise "—".
- **vs. shortest:** extra distance compared with the shortest *drivable* result.
- **Method:** how the order was found, and whether it's guaranteed best.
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
- The Lab's map preview always connects stops with dashed straight lines and
  is labeled that way, even with a key. Use the planner map to see the road route.
- Road data comes from a single matrix request per comparison. If that request
  fails, the Lab says so and compares straight-line distances instead.

## Project structure

```
app.py                  Entry point: page setup, theme assets, navigation between pages
app_pages/
  planner.py            Route planner page: planning and delivery screens
  research_lab.py       Research Lab page: compare algorithms, apply a sequence
routewise/
  route_session.py      The driver's route and every operation on it (no Streamlit)
  planning.py           Optimize a RouteSession and describe the outcome (no Streamlit)
  delivery.py           Progress and "left on the plan" numbers (no Streamlit)
  theme.py              Design tokens: colors, fonts, radii; writes .streamlit/config.toml
  ui_services.py        Streamlit glue: cached services, session state, notices
  ui/
    styles.py           Loads the stylesheet and the theme script
    components.py       Header, notices + Undo, badges, route status, summary, view switch
    stop_list.py        Stop rows and the Edit panel
    assets/app.css      RouteWise styles (uses only theme CSS variables)
    assets/theme_bridge.js  Follows Streamlit's light/dark theme; Appearance buttons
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
  reachability.py       Marking and explaining connections with no road (inf)
  optimizer.py          Stop ordering (priorities + locks; exhaustive or heuristic search)
  held_karp.py          Exact shortest order (Held-Karp), shared by optimizer and Lab
  stops.py              Move up/down, restore order, reset priorities, next stop
  navigation.py         Google Maps / Apple Maps / Waze links
  map_view.py           Folium (Leaflet) map: numbered pins, light/dark styling
  formatting.py         Miles and minutes
  sample_data.py        Sample WNY landmarks for preview mode
docs/ARCHITECTURE.md    How the code is layered, and the path to a mobile app
tests/                  pytest: logic, theme files, simulated OpenRouteService, full-page AppTest flows
.env.example            Template for optional settings
```

To change colors, edit `routewise/theme.py`, then run `python -m routewise.theme`.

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
  It also can't know about missing roads (rivers, closed areas): every pair counts as connected.
- With 9 or 10 stops of the same priority, the optimizer uses a heuristic and
  says so. Its result is usually good but not guaranteed to be the shortest.
- Driving times from OpenRouteService don't include live traffic or time spent at each stop.
- **Reordering uses Move up / Move down buttons, not drag and drop.** Drag and drop would need a
  third-party Streamlit component, and buttons are more reliable on phones.
- **It's a web page, not a phone app**: no offline mode, no live GPS position, no
  background notifications. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the path to a mobile app.
- The "all remaining stops" Google Maps link includes at most 10 stops (a Google Maps URL limit).
- One driver, one route at a time. No accounts, dispatch, or customer messaging.
- The map needs an internet connection to load map tiles.
