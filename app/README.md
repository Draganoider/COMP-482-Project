# App

Layer 3, the presentation: a map of Pacific Palisades that shows the evacuation plan our
algorithms compute. It has two views, switched by the tabs at the top of the panel:

- **Rate (layer 1)**: the layer 1 max flow in cars per hour, its minimum cut and its routes.
- **Over time (layer 2)**: the evacuation step by step on layer 2's time-expanded network, with
  cars leaving the homes, the intersections where they queue, the roads that are full at each
  step and, in two scenarios, E4's spreading fire and the roads it closes (issue #47).

It only displays what the Python code in `src/evac/` computes, so the report's analysis describes
everything the demo shows (plan D7). The stack is decision D15 in the
[plan](../docs/plan.md#decisions).

## Start it

From the repository root, with the virtual environment active:

```bash
pip install -e ".[app]"      # once: FastAPI and Uvicorn
python app/server.py         # serves http://127.0.0.1:8000/ and opens it in a browser
```

Options: `--port 8080`, `--no-browser`, and `--refresh` to rerun both exports first (about a
minute, most of it the timeline's six max flows). The data files are committed, so the server
normally starts at once; it runs an export only if its files are missing. The page loads
MapLibre, deck.gl and the map tiles from the internet, so the computer needs a connection.

`http://127.0.0.1:8000/?view=time&scenario=east_calm&solver=edmonds_karp&t=720` opens the time
view on a scenario (`none`, `east_calm`, `west_santa_ana`), a schedule (`ford_fulkerson`,
`edmonds_karp`) and a time in seconds; that is how the screenshots were set up.

## Rate view (layer 1)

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

## Over time view (layer 2)

![No fire, 15 minutes in: queues (red) at the south-eastern and north-eastern exits, where the
road ahead is full](screenshots/timeline-no-fire-queues.png)

![The eastern fire in calm air at 12 minutes: closed roads edged in orange, and cars held behind
them in red](screenshots/timeline-fire-east-queues.png)

![The western fire under a Santa Ana wind at 13 minutes: the burnt area and the roads it has
closed](screenshots/timeline-fire-west-closed-roads.png)

The time slider runs over the 24-minute horizon in 45-second steps (D16); Play runs it at 60
model seconds per second (30x and 120x in the menu). Pick a **scenario** (no fire, or one of
E4's fires) and a **schedule** (the solver whose max flow is shown).

| On the map | What it is | Where the number comes from |
|---|---|---|
| Cyan dots | A group of cars (10 here: one home's) on its route from the decomposition, at its place at this time | `src/evac/decompose.py` on the time-expanded flow; the step each car enters and leaves each road is the model's |
| Red circles with a glow | Cars held at an intersection whose next road can take no more cars this step (full, or closed by the fire): a queue. Sized by cars | Holdover flow (`src/evac/time_expanded.py`) and the next road copy's flow and capacity |
| Purple rings | Cars the flow holds at an intersection although the road ahead had room | Holdover flow |
| Road colour | Cars entering the road this step as a share of what it takes per step, blue to orange; dull blue: cars on it, none entering; grey: empty | Flow on the road's copies in the time-expanded network |
| Pink glowing roads | Road copies on the time-expanded minimum cut at this step: the roads that limit how many cars get out | `src/evac/min_cut.py` on the time-expanded network |
| Orange-edged black roads | Roads the fire has closed | `road_closing_times` in `src/evac/fire.py`, through E4 |
| Orange to brown squares | 100 m cells the fire has reached, bright when it has just arrived | `fire_arrival_times` in `src/evac/fire.py`, through E4 |
| White dot with an orange ring | The ignition point | E4's `IGNITIONS` |
| Blue and pink dots | Homes whose cars all get out by 24 minutes, and homes this flow leaves cars at | The flow on each home's supply edge |
| Green circles | Exits, sized by cars out through each by 24 minutes | The flow into *t* |
| Panel numbers | Cars out now and by 24 minutes, driving, held (blocked), still at home, full roads and cut roads this step | Per-step totals in the export |

**Read it with this in mind.**

- **Only about half the cars get out** (4,000 of 7,850 with no fire), because E4 assumes 10 cars
  at every home (D17) and the horizon is 24 minutes (D16). Those are illustrative assumptions,
  not data, and the panel says so.
- **The max flow maximises the cars out by 24 minutes and nothing else.** It doesn't prefer
  leaving early, so when and where cars wait is one schedule that reaches the maximum, not a
  forecast. The two solvers show this: Ford-Fulkerson's flow holds up to 1,440 cars at
  intersections with no fire, Edmonds-Karp's at most 90, for the same 4,000 cars out
  ([findings.md](../docs/llm-wiki/findings.md), 2026-12-02). Red circles (the road ahead is
  full) are the queues worth reading; purple ones are slack in the schedule.
- **The minimum cut doesn't depend on the schedule**: both solvers give the same cut (the
  residual graph's reachable set is the same for every max flow), and the tests check it.
- **Display only:** a car's position within a step is drawn moving evenly along its road (the
  model knows only the step it enters a road and the step it arrives); burnt cells fade from
  orange to brown over 6 minutes; dot sizes and colours.

## How it works

```
experiments/export_app_data.py      ->  results/app/network.json     ->  app/server.py      ->  app/static/
  (src/evac: Edmonds-Karp, min cut,      (roads with geometry, flows,     (FastAPI:              app.js: rate view
   decomposition)                        cut, homes, exits, routes)       /api/network,          (MapLibre, deck.gl)
experiments/export_app_timeline.py  ->  results/app/timeline_*.json  ->   /api/timelines,        timeline.js: time view
  (E4's network and fires; src/evac:     (per step: road copy and         /api/timeline/
   Ford-Fulkerson, Edmonds-Karp, min     holdover flows, cut; routes,     {scenario}/{solver})
   cut, decomposition)                   fire; 220-330 KB each)
```

- `app/server.py` serves the page and the data files, and runs an export first if its files are
  missing. It computes nothing itself.
- `app/static/app.js` draws the rate view and runs the clock; `app/static/timeline.js` draws the
  time view. They turn the numbers into colours, widths and positions; they compute no flows,
  cuts, routes or fire.
- `experiments/export_app_timeline.py` imports E4's own functions (network, speeds, fires,
  supply, step and horizon) rather than copying their constants, so the map shows E4's model. It
  reads each road copy back to its road through `TimeExpanded.road_copy_of`, which
  `build_time_expanded` records.
- The base map is [OpenFreeMap](https://openfreemap.org/)'s vector tiles (no API key). The tiles'
  attribution, "OpenFreeMap © OpenMapTiles Data from OpenStreetMap", is shown bottom right and
  must stay visible. Credits are in [docs/references.md](../docs/references.md).

## The fire

The fires on the map are E4's, precomputed: the eastern ignition in calm air and the western one
under a Santa Ana wind (the fire that costs the most cars by 24 minutes in E4). Adding another
of E4's fires is one line in `SCENARIOS` in `experiments/export_app_timeline.py` and a rerun.

**Not built: choosing an ignition point on the map.** `/api/fire` answers 501. Building it would
run `export_scenario` for the point in the query (about ten seconds per solve) and return the
same shape of data as `/api/timeline`.

## Screenshots

Taken in a browser at 1280 × 800 and saved as 800 × 500 PNGs.
Retake them when the map changes.
