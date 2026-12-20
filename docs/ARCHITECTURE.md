# RouteWise WNY architecture

RouteWise is a Streamlit web app today. The code is split so that the route
logic doesn't depend on Streamlit, which keeps it testable and leaves a clear
path to a phone app later.

## Layers

```
Streamlit pages          app.py, app_pages/planner.py, app_pages/research_lab.py
  │  layout only: which pieces appear in which state
  ▼
UI helpers (Streamlit)   routewise/ui/  (components, stop_list, styles, assets)
  │  stop rows, Edit panel, notices + Undo, header, theme script and CSS
  ▼
Streamlit glue           routewise/ui_services.py
  │  session state, cached services, notices, undo record
  ▼
Plain-Python core        routewise/route_session.py   the route + every edit (state machine: plan / deliver)
(no Streamlit imports)   routewise/planning.py        optimize a route, describe the outcome
                         routewise/delivery.py        progress and "left on the plan"
                         routewise/optimizer.py, held_karp.py, reachability.py, stops.py
                         routewise/research/          Research Lab algorithms and metrics
  ▼
Services                 routewise/geocoding.py, routing.py   (OpenRouteService, Nominatim, samples)
                         routewise/navigation.py              (Google Maps / Apple Maps / Waze links)
                         routewise/theme.py                   (design tokens; no Streamlit import)
```

Rules the code follows:

- Modules in the core and services layers never import `streamlit`
  (tests run them directly).
- Pages don't change route data themselves. They call `RouteSession`
  methods from widget callbacks.
- Messages are data (`OptimizeOutcome`, notices with title + detail), so a
  different front end can show them in its own way.

## Theme

`routewise/theme.py` is the single source of colors, type and radii. It
writes Streamlit's native light/dark config (`python -m routewise.theme`) and
the CSS variables RouteWise's own elements use. A mobile app could export the
same tokens to its platform's format (JSON for React Native, an
`xcassets` color set for iOS, `colors.xml` for Android).

## Path to a mobile app

No mobile code exists yet. The likely steps:

1. **HTTP API around the core.** A small FastAPI (or similar) service that
   keeps a `RouteSession` per driver and exposes it. Roughly:

   | Endpoint | Calls |
   |---|---|
   | `GET /route` | `RouteSession` as JSON (start, stops, mode, next stop) |
   | `POST /route/start` | `set_start` (after geocoding) |
   | `POST /route/stops` / `PATCH /route/stops/{id}` / `DELETE /route/stops/{id}` | `add_stop`, `update_location`, `set_priority`, `set_locked`, `set_delivered`, `move`, `remove_stop` |
   | `POST /route/optimize` | `planning.optimize_session` → `OptimizeOutcome` |
   | `POST /route/deliveries/start`, `POST /route/edit` | `start_deliveries`, `edit_route` |
   | `GET /route/summary` | `delivery.summarize` |
   | `POST /lab/compare` | `research.compare.run_comparison` |

   The OpenRouteService key stays on the server; the app never sees it.

2. **Persistence.** Today a route lives only in the browser session. An API
   needs storage (SQLite or Postgres) keyed by driver, plus sign-in.

3. **Phone client.** React Native, Flutter, or native apps. These add what a
   web page can't do well: live GPS position (so "left on the plan" can start
   from where the driver actually is), offline use, background notifications,
   and handing off to the navigation app.

4. **Keep the web app** as the planning and Research Lab tool, calling the same
   API instead of holding state in Streamlit.

`RouteSession` is a dataclass with ids on every stop, so serializing it to
JSON is straightforward. Undo records (`RemovedStop`, `ClearedStops`, order
lists) are plain data too.
