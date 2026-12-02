# App

Layer 3, the presentation: a map of Pacific Palisades that shows the evacuation plan our
algorithms compute. **This version has no fire** (layer 2 is still being built); it shows the
layer 1 max flow. It only displays what the Python code in `src/evac/` computes, so the report's
analysis describes everything the demo shows (plan D7). The stack is decision D15 in the
[plan](../docs/plan.md#decisions).

## Start it

From the repository root, with the virtual environment active:

```bash
pip install -e ".[app]"      # once: FastAPI and Uvicorn
python app/server.py         # serves http://127.0.0.1:8000/ and opens it in a browser
```

Options: `--port 8080`, `--no-browser`, and `--refresh` to rerun the export first. The page loads
MapLibre, deck.gl and the map tiles from the internet, so the computer needs a connection.

## What it shows

![The whole study area: the minimum-cut roads in pink along the boundary, the exits in green](screenshots/overview.png)

![Cars moving along the minimum-cut roads into the exits at the Santa Monica boundary](screenshots/bottlenecks-and-cars.png)

![Palisades Drive on the light base map: cars cross the bottleneck road, then drive the full road north to the exit](screenshots/palisades-drive-light.png)

| On the map | What it is | Where the number comes from |
|---|---|---|
| Road colour | The road's flow as a share of its capacity, blue (light) to orange (full); grey roads carry nothing | `src/evac/edmonds_karp.py`, capacities from `experiments/evacuation_network.py` |
| Pink glowing roads | The 55 roads on the minimum cut: the bottlenecks | `src/evac/min_cut.py` |
| Moving dots | Cars on the routes of the flow decomposition; each route sends one dot per period for about every 100 cars/hour it carries | `src/evac/decompose.py` |
| Green circles | The 33 boundary exits, sized by the cars per hour the flow sends out through each | The flow on each exit's edge to *t* |
| Blue dots | The 785 home intersections; ringed if the flow sends cars from it | The flow on each home's edge from *s* |
| Panel numbers | Max flow, min-cut capacity and roads, routes, roads carrying flow | `meta` in `results/app/network.json` |

Hover over a road, car, exit or home for its numbers. The panel toggles each layer, pauses the
cars, changes their speed, and switches between a dark and a light base map.

**Read it with this in mind.** Almost every route is one road long, and only 40 of the 785 homes
send cars: Edmonds-Karp's max flow uses the homes next to the exits, since every home joins *s*
without limit (recorded in [findings.md](../docs/llm-wiki/findings.md)). The max flow measures
how many cars per hour the exits can take, not where cars start or how they cross the area.
**The cars' speed on screen is for display only**: layer 1 computes no travel times, so the
animation pace (`DISPLAY_METRES_PER_SECOND` and `PERIOD_SECONDS` in the export script) is not a
travel-time model and no number should be read from it.

## How it works

```
experiments/export_app_data.py  ->  results/app/network.json  ->  app/server.py  ->  app/static/
  (src/evac: Edmonds-Karp,          (roads with geometry,        (FastAPI:           (MapLibre base map,
   min cut, decomposition)           flows, cut, homes, exits,    / and              deck.gl layers,
                                     routes; 700 KB, committed)   /api/network)      animation clock)
```

- `app/server.py` serves the page and the data file, and runs the export first if the file is
  missing. It computes nothing itself.
- `app/static/app.js` turns the numbers into colours, widths and positions, and runs the clock
  for deck.gl's `TripsLayer`. It computes no flows, cuts or routes.
- The base map is [OpenFreeMap](https://openfreemap.org/)'s vector tiles (no API key). The tiles'
  attribution, "OpenFreeMap © OpenMapTiles Data from OpenStreetMap", is shown bottom right and
  must stay visible. Credits are in [docs/references.md](../docs/references.md).

## Adding the fire

Left for when layer 2 (issues #31–#33) merges. The hooks are in place, and nothing is drawn
through them yet:

1. **Data.** `results/app/network.json` has `"fire": null`. Write the fire there (burn time per
   map cell, the time each road closes) and the time-expanded flow's routes, from a function in
   `experiments/` like `export_app_data.export`, so every number still comes from `src/evac/`. If
   the routes come from the time-expanded network, set each route's `timestamps` from its real
   travel times, and the animation stops being display-only.
2. **Server.** `/api/fire` in `app/server.py` answers 501 now. Make it take the ignition point,
   rerun the fire model and the time-expanded max flow for it, and return the data in the same
   shape.
3. **Page.** `fireLayers(fire)` in `app/static/app.js` returns no layers now; return the fire's
   deck.gl layers there (a `PolygonLayer` or `BitmapLayer` of the burnt area at the current time),
   grey out closed roads in `roadColor`, and put the ignition control in `#fire-controls` in
   `index.html`.

## Screenshots

Taken in a browser at 1280 × 800 and saved as 800 × 500 PNGs.
Retake them when the map changes.
