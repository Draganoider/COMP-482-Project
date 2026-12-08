# App

Layer 3, the presentation: a map of Pacific Palisades that shows the evacuation plan our
algorithms compute. It has two views, switched by the tabs at the top of the panel:

- **Rate (layer 1)**: the layer 1 max flow in cars per hour, its minimum cut and its routes.
- **Over time (layer 2)**: the evacuation playing out on layer 2's time-expanded network, with
  cars leaving the homes, the traffic jams where they wait, the exits they leave by, a clock, a
  cars-out bar, a chart and a line saying what is happening and, in two scenarios, E4's spreading
  fire and the roads it closes (issues #47 and #49).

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
`edmonds_karp`) and a time in seconds; that is how the screenshots were set up. `?basemap=light`
starts on the light base map; the report's map figure (`report/final/figures/map-overview.png`) is
`http://127.0.0.1:8000/?basemap=light` at 1280 × 760 with a device scale factor of 2.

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

![The eastern fire in calm air, playing from the start to 14 minutes: cars leave the homes, jams
grow and shrink, exits flash as cars reach them, and the fire spreads and closes roads](screenshots/timeline.gif)

![No fire, 3:20 in: the clock and the cars-out bar at the top, the biggest jam named in the "Now"
line and circled on the map, and the chart of cars at home, driving, waiting and out under the
timeline](screenshots/timeline-no-fire-jams.png)

![The eastern fire in calm air at 12 minutes: the burnt area, the roads it has closed in red, and
jams at the western exits](screenshots/timeline-fire-east.png)

![The end of the no-fire scenario: 4,000 of 7,850 cars out; the homes still holding cars are the
ones far from the exits](screenshots/timeline-end.png)

Press **Play**: the 24-minute horizon (45 s steps, D16) plays in one minute at the default 24×
(12×, 48× and 96× in the menu); drag the slider or click the chart to jump. Pick a **scenario**:
no fire, or one of E4's fires. The view is built for someone seeing it for the first time
(issue #49), so by default it shows only four things, with a legend in plain words:

| On the map | What it is | Where the number comes from |
|---|---|---|
| Cyan dots | A group of 10 cars (one home's) on its route, leaving home, waiting and reaching its exit at the model's steps | `src/evac/decompose.py` on the time-expanded flow |
| Red circles | A traffic jam: cars waiting at an intersection because the road ahead can take no more cars this step (full, or closed by the fire). They grow and shrink with the number of cars | Holdover flow (`src/evac/time_expanded.py`) and the next road copy's flow and capacity |
| Green circles | Exits, growing with the cars out through each so far; a ring flashes out as each group of cars reaches one | The flow into *t*, per step |
| Blue dots | Homes that still have cars waiting to leave; grey once they are empty | The flow on each home's supply and holdover edges |
| Orange to brown squares, red roads | With a fire: the 100 m cells it has reached, and the roads it has closed (each glows as it closes) | `fire_arrival_times` and `road_closing_times` in `src/evac/fire.py`, through E4 |

Around the map:

- **Top:** a big clock, an *X of 7,850 cars out* bar (the tick marks the most the roads can get
  out by 24 minutes), and a **"Now" line** that says what is happening: the evacuation order, the
  first cars out, the biggest jam with its OpenStreetMap road name and size (circled on the map),
  a main road the fire closes, and the end. The export writes one line per step (`story` in
  `export_app_timeline.py`, from that step's numbers); the page only shows the current one.
- **Bottom:** the timeline and a stacked chart of the cars at home, driving, waiting at a
  junction and out at every step, with a playhead.

**More layers and the numbers** (closed by default) adds: **busy roads** (cars on a road as a
share of the most it holds at once, its per-step capacity times its travel time in steps; this
replaced #47's cars *entering* a road per step, which flickered), **bottleneck roads** (the
time-expanded minimum cut at this step), **schedule slack** (cars held although the road ahead
had room, purple), the **schedule** picker and the panel numbers.

![More layers on the western fire at 10 minutes: busy roads from blue to orange and the
bottleneck roads in pink](screenshots/timeline-more-layers.png)

**Read it with this in mind.**

- **Only about half the cars get out** (4,000 of 7,850 with no fire), because E4 assumes 10 cars
  at every home (D17) and the horizon is 24 minutes (D16). Those are illustrative assumptions,
  not data, and the panel says so.
- **The max flow maximises the cars out by 24 minutes and nothing else**, so when and where cars
  wait is one schedule that reaches the maximum, not a forecast. The two solvers show this: the
  default is Edmonds-Karp's schedule; Ford-Fulkerson's (under *More layers*) holds far more cars
  at intersections for the same cars out ([findings.md](../docs/llm-wiki/findings.md)).
- **Loops are drawn as waits (D19).** A time-expanded max flow can drive a group of cars round a
  block and back instead of holding it at an intersection: the same thing to the model, but it
  looks like traffic. The export replaces every such loop by waiting where it starts, if the
  intersection stays open (`wait_instead_of_loops`): a max flow with the same cars out at every
  step and the same minimum cut, which the tests check. The panel says how many loops each
  schedule had.
- **The minimum cut doesn't depend on the schedule**: both solvers give the same cut, and the
  tests check it.
- **Display only:** the model moves in whole 45 s steps. Between two steps, every count, circle
  size and road colour is interpolated linearly from the two steps' exported values; a group of
  cars drives at one even pace between the places the model makes it wait (it leaves, waits and
  gets out at exactly the model's steps); a burning cell grows in over its first minute and fades
  from orange to brown over the next six; exits flash for 24 model seconds per group of cars. The
  page says so under the legend.

Before #49 the view snapped to new values once per step, coloured roads by the cars entering them
each step, showed 11 legend items and drew Ford-Fulkerson's schedule by default:

![The view before issue #49, at the start of the no-fire scenario: 300 roads already orange and an
11-item legend](screenshots/timeline-before-start.png)

## How it works

```
experiments/export_app_data.py      ->  results/app/network.json     ->  app/server.py      ->  app/static/
  (src/evac: Edmonds-Karp, min cut,      (roads with geometry, flows,     (FastAPI:              app.js: rate view
   decomposition)                        cut, homes, exits, routes)       /api/network,          (MapLibre, deck.gl)
experiments/export_app_timeline.py  ->  results/app/timeline_*.json  ->   /api/timelines,        timeline.js: time view
  (E4's network and fires; src/evac:     (per step: road copy and         /api/timeline/
   Ford-Fulkerson, Edmonds-Karp, min     holdover flows, cut; routes,     {scenario}/{solver})
   cut, decomposition, loops as waits,   fire, one "now" line per step;
   story lines)                          230-340 KB each)
```

- `app/server.py` serves the page and the data files, and runs an export first if its files are
  missing. It computes nothing itself.
- `app/static/app.js` draws the rate view and runs the clock; `app/static/timeline.js` draws the
  time view. They turn the numbers into colours, widths and positions, and the time view
  interpolates them between steps for display; they compute no flows, cuts, routes, fire or
  story lines.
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

The rate view's were taken in a browser at 1280 × 800 and saved as 800 × 500 PNGs. The time
view's (`timeline-*.png`, issue #49) were taken at 1366 × 800 in headless Microsoft Edge driven
over the DevTools protocol, seeking with `Timeline.seek(seconds)` from the page's console, and
saved as 256-colour PNGs; `timeline.gif` is 211 such frames 4 model seconds apart (the eastern
fire in calm air, 0 to 14 minutes), cropped to the map and scaled to 48 %. `timeline-before-*.png` show the view
as #47 left it, for comparison. `?layers=busy,cut,slack` in the URL turns the extra layers on.
Retake them when the map changes.
