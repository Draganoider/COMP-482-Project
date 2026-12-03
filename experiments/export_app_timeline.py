"""Export the evacuation over time for the map app: cars, queues, full roads and the fire.

Issue #47 (layer 3 on top of layer 2). One command, from the repository root:

    python experiments/export_app_timeline.py

For a few of E4's scenarios (no fire, and fires that cost cars), it builds layer 2's
time-expanded network exactly as E4 does (src/evac/time_expanded.py: 45 s steps, a 24-minute
horizon, 10 cars per home; decisions D16 and D17), solves its max flow with our own
Ford-Fulkerson and Edmonds-Karp, decomposes each flow into timed car routes
(src/evac/decompose.py), finds the time-expanded network's minimum cut (src/evac/min_cut.py), and
writes results/app/timeline_<scenario>_<solver>.json plus an index, results/app/timelines.json.
Each file holds:

- per step: the cars entering and driving each road (the flow on its road copies), the road
  copies on the minimum cut, and the cars waiting at each intersection (the flow on its holdover
  edges), split into cars still at home and cars that have left home and are held on the way;
- per step, too: the cars reaching each exit, and the road each blocked car waits to drive onto;
- the cars out by each step, each road's per-step capacity, every home's cars and the cars the
  flow sends from it, and the timed route of every group of cars in the decomposition;
- with a fire: its arrival time in every grid cell it reaches by the horizon (src/evac/fire.py)
  and each road's closing time;
- one "what's happening now" line per step (`story`): the biggest jam with its OpenStreetMap road
  name, the first cars out, a main road the fire closes, read from that step's numbers, so the
  map only picks the line for the step it shows (issue #49).

Loops are drawn as waits (plan D19). A time-expanded max flow can drive a group of cars round a
block and back instead of holding it at an intersection, which looks like traffic on the map.
With UNLOOP, every route's loops are replaced by waiting where they start
(`wait_instead_of_loops`), and everything above is read from the flow those routes add up to: a
max flow with the same cars out at every step and the same minimum cut.

Every number comes from src/evac/ through E4's own functions (experiments/e4_fire_cost.py),
which this script imports rather than copies, so the map shows E4's model. Roads are named by
their FlowNetwork id in results/app/network.json (2 * i for the i-th road of the snapshot), so
the map takes their geometry from there.

Why two solvers. A max flow on the time-expanded network maximises the cars out by the horizon
and nothing else: it doesn't prefer leaving early, so when and where cars wait depends on which
max flow the algorithm finds. Both solvers get the same number of cars out, and the minimum cut
(from the residual graph's reachable set, the same for every max flow) is the same, but their
schedules differ, so the map shows both. A car held at an intersection whose next road can take
no more cars at that step (its road copy is full, or the fire has closed it) is flagged
`blocked`: it is waiting for room. Other held cars could have driven on; the flow just didn't.
"""

import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e4_fire_cost as e4  # noqa: E402

from evac.decompose import decompose_flow  # noqa: E402
from evac.edmonds_karp import edmonds_karp  # noqa: E402
from evac.ford_fulkerson import ford_fulkerson  # noqa: E402
from evac.min_cut import min_cut  # noqa: E402
from evac.time_expanded import (  # noqa: E402
    build_time_expanded,
    cars_out_by_step,
    closing_step,
    max_cars_out,
    per_step_capacity,
)

OUTPUT_DIR = Path(__file__).resolve().parents[1] / "results" / "app"
INDEX = "timelines.json"

# Which of E4's scenarios the map offers: no fire; the fire that costs the most cars by 24
# minutes in results/e4/e4_fire_cost.csv (west, Santa Ana wind); and the eastern fire in calm
# air, near the eastern exits. Each solve takes seconds; six files keep the export about a minute.
SCENARIOS = {
    "none": None,
    "east_calm": ("east", "calm"),
    "west_santa_ana": ("west", "santa_ana"),
}
SOLVERS = {
    "ford_fulkerson": ("Ford-Fulkerson", ford_fulkerson),  # E4's solver (D16)
    "edmonds_karp": ("Edmonds-Karp", edmonds_karp),
}
WIND_LABELS = {"calm": "calm air", "santa_ana": "Santa Ana wind"}
SUPPLY = "10_per_home"  # E4's finite supply (D17)
HORIZON_MIN = e4.HORIZONS_MIN[-1]  # E4's longest horizon, 24 minutes (D16)
DECIMALS = 5  # coordinates to about a metre, as in export_app_data.py
# Draw every route's loops as waits (plan D19): a time-expanded max flow can drive cars round a
# block instead of holding them, which looks like traffic but is the same as waiting.
UNLOOP = True


def scenario_file(scenario, solver, output_dir=OUTPUT_DIR):
    return Path(output_dir) / f"timeline_{scenario}_{solver}.json"


def _is_holdover(network, expanded, e):
    """(v, k) -> (v, k + 1) and not a road copy: a loop road can also join v to itself."""
    u, v = network.tail(e), network.head(e)
    return (
        e not in expanded.road_copy_of
        and isinstance(u, tuple)
        and isinstance(v, tuple)
        and isinstance(u[1], int)
        and isinstance(v[1], int)
        and u[0] == v[0]
        and v[1] == u[1] + 1
    )


def wait_instead_of_loops(nodes, edges, holdover_edge):
    """A route with every loop in space replaced by waiting where the loop starts.

    `nodes` and `edges` are one path of the decomposition (s, (home, "supply"), (home, 0), ...,
    (exit, k), t). Where the route leaves intersection v at step k and comes back to v at step
    k' > k, it is sent instead along the holdover edges (v, k) -> (v, k + 1) -> ... -> (v, k'),
    if they all exist (the intersection is open the whole time). The rest of the route, and so
    the step it reaches its exit, is unchanged. Holdover edges carry any number of cars, and the
    route now uses only fewer road copies, so the flow it adds up to is still a feasible flow of
    the same value: a max flow, with the same cars out by every step. Returns the new nodes and
    edges and the number of loops replaced.
    """
    out_nodes, out_edges = list(nodes[:3]), list(edges[:2])
    replaced = 0
    i = 2  # nodes[2] = (home, 0); the last node is t and nodes[-2] the exit
    while i < len(nodes) - 1:
        v, k = nodes[i]
        last = max(j for j in range(i, len(nodes) - 1) if nodes[j][0] == v)
        waits = [holdover_edge.get((v, step)) for step in range(k, nodes[last][1])]
        if last > i and all(e is not None for e in waits):
            for step, e in zip(range(k + 1, nodes[last][1] + 1), waits, strict=True):
                out_edges.append(e)
                out_nodes.append((v, step))
            replaced += 1
            i = last
        if i < len(nodes) - 1:
            out_edges.append(edges[i])
            out_nodes.append(nodes[i + 1])
        i += 1
    return out_nodes, out_edges, replaced


def timeline(expanded, result, roads_t, unloop=False):
    """Read a solved time-expanded network back per step, per road and per intersection.

    `roads_t` are the TimedRoads given to `build_time_expanded`; road i is reported as i, and an
    intersection by its node id. Returns plain Python values (see the module docstring), every
    count straight from the flow, its decomposition or the minimum cut.

    With `unloop`, every loop a route drives (leaving an intersection and coming back to it) is
    replaced by waiting at that intersection (`wait_instead_of_loops`), and everything is read
    from the flow those routes add up to: a max flow of the same value, with the same cars out by
    every step and the same minimum cut (plan D19). Without it, the solver's own flow is read.
    """
    network = expanded.network
    horizon = expanded.horizon

    decomposition = decompose_flow(network, expanded.s, expanded.t, result.flow)
    if decomposition.cycles:
        raise RuntimeError("a time-expanded flow has no cycles: time only moves forward")
    holdover_edge = {
        network.tail(e): e for e in network.edges() if _is_holdover(network, expanded, e)
    }
    holdover_ids = set(holdover_edge.values())
    paths, loops, unlooped_routes = [], 0, 0
    for p in decomposition.paths:
        nodes, edges = list(p.nodes), list(p.edges)
        if unloop:
            nodes, edges, replaced = wait_instead_of_loops(nodes, edges, holdover_edge)
            loops += replaced
            unlooped_routes += 1 if replaced else 0
        paths.append((p.amount, nodes, edges))
    flow = defaultdict(int)
    for amount, _nodes, edges in paths:
        for e in edges:
            flow[e] += amount
    if not unloop and any(flow[e] != result.flow[e] for e in network.edges()):
        raise RuntimeError("the decomposition doesn't add up to the flow")

    entering = [defaultdict(int) for _ in range(horizon + 1)]
    on_road = [defaultdict(int) for _ in range(horizon + 1)]
    copy_cap = {}
    for e, (i, k) in expanded.road_copy_of.items():
        copy_cap[(i, k)] = network.capacity(e)
        f = flow[e]
        if f > copy_cap[(i, k)]:
            raise RuntimeError(f"road copy {e} carries more than its capacity")
        if f:
            entering[k][i] += f
            for step in range(k, k + roads_t[i].travel_steps):
                on_road[step][i] += f

    holdover = [defaultdict(int) for _ in range(horizon + 1)]
    for (node, k), e in holdover_edge.items():
        if flow[e]:
            holdover[k][node] += flow[e]

    cut = min_cut(network, result, expanded.s)
    cut_copies = [[] for _ in range(horizon + 1)]
    cut_homes = []
    for e in cut.cut_edges:
        if e in expanded.road_copy_of:
            i, k = expanded.road_copy_of[e]
            cut_copies[k].append(i)
            if flow[e] != network.capacity(e):
                raise RuntimeError("a road copy on the minimum cut must be full in a max flow")
        elif network.tail(e)[1] == "supply":
            cut_homes.append(network.tail(e)[0])  # every car of this home gets out
        else:
            raise RuntimeError(f"unexpected edge {e} on the time-expanded minimum cut")

    at_home = [defaultdict(int) for _ in range(horizon + 1)]
    queued = [defaultdict(int) for _ in range(horizon + 1)]
    blocked = [defaultdict(int) for _ in range(horizon + 1)]
    # Blocked cars by the road they wait for: [step][(node, road)] -> cars.
    waiting_for = [defaultdict(int) for _ in range(horizon + 1)]
    exit_arrivals = [defaultdict(int) for _ in range(horizon + 1)]
    routes = []
    for amount, nodes, edges in paths:
        home = nodes[1][0]  # s -> (home, "supply") -> (home, 0) -> ...
        legs, waits = [], []
        for e in edges:
            if e in expanded.road_copy_of:
                i, k = expanded.road_copy_of[e]
                legs.append([i, k, k + roads_t[i].travel_steps])
            elif e in holdover_ids:
                node, k = network.tail(e)
                waits.append((node, k, len(legs)))  # node, step, legs driven before it
        for node, k, driven in waits:
            if driven == 0:
                at_home[k][node] += amount
                continue
            queued[k][node] += amount
            if driven < len(legs):
                nxt = legs[driven][0]
                cap = copy_cap.get((nxt, k))  # None: no copy leaves at k (closed by the fire)
                if cap is None or entering[k][nxt] >= cap:
                    blocked[k][node] += amount
                    waiting_for[k][(node, nxt)] += amount
        exit_node, out_step = nodes[-2]
        exit_arrivals[out_step][exit_node] += amount
        routes.append(
            {"home": home, "exit": exit_node, "cars": amount, "out_step": out_step, "legs": legs}
        )

    for k in range(horizon + 1):
        for node, cars in holdover[k].items():
            if at_home[k][node] + queued[k][node] != cars:
                raise RuntimeError(f"routes don't cover the holdover flow at {node} step {k}")

    def pairs(d):
        return [[key, value] for key, value in sorted(d.items()) if value]

    # Every home's cars, from the capacities of the supply edges (h, "supply") -> (h, 0).
    supply = sum(network.capacity(e) for e in network.edges() if network.tail(e)[1:] == ("supply",))
    full = [0] * (horizon + 1)
    for (i, k), cap in copy_cap.items():
        if cap and entering[k][i] == cap:
            full[k] += 1

    steps = []
    out = cars_out_by_step(expanded, result)
    total = 0
    for k in range(horizon + 1):
        total += sum(exit_arrivals[k].values())
        if total != out[k]:
            raise RuntimeError(f"the routes' exit steps don't match the flow into t at step {k}")
        steps.append(
            {
                "step": k,
                "out": out[k],
                "driving": sum(on_road[k].values()),
                "held": sum(queued[k].values()),
                "held_blocked": sum(blocked[k].values()),
                # Cars the flow holds at home now, plus the cars it never sends.
                "at_home_total": sum(at_home[k].values()) + supply - result.value,
                "full_roads": full[k],
                "entering": pairs(entering[k]),
                "on_road": pairs(on_road[k]),
                "at_home": pairs(at_home[k]),
                "queued": pairs(queued[k]),
                "blocked": pairs(blocked[k]),
                # [node, road, cars]: blocked cars by the road they wait to drive onto.
                "waiting_for": [[v, i, c] for (v, i), c in sorted(waiting_for[k].items())],
                "exits": pairs(exit_arrivals[k]),  # [exit, cars reaching it at this step]
                "cut": sorted(cut_copies[k]),
            }
        )
    routes.sort(key=lambda r: (r["legs"][0][1] if r["legs"] else 0, -r["cars"]))
    return {
        "value": result.value,
        "supply": supply,
        "paths": len(decomposition.paths),
        "loops_replaced": loops,
        "routes_unlooped": unlooped_routes,
        "cut_capacity": cut.capacity,
        "cut_homes": sorted(cut_homes),
        "steps": steps,
        "routes": routes,
        "road_capacity_per_step": [
            per_step_capacity(r.capacity, expanded.step_seconds) for r in roads_t
        ],
    }


def lonlat(proj, x, y):
    """E4's projection (metres east and north of the centre) back to [lon, lat]."""
    return [round(proj.lon0 + x / proj.kx, DECIMALS), round(proj.lat0 + y / proj.ky, DECIMALS)]


def fire_data(grid, proj, fire_run, ignition, wind_name, roads, horizon_min):
    """The fire's cells that burn by the horizon, as [row, col, minutes], the grid in lon/lat,
    and each road's closing time; all from src/evac/fire.py through E4's run_fires."""
    fire = fire_run["fire"]
    cells = sorted([r, c, round(m, 2)] for (r, c), m in fire.arrival.items() if m <= horizon_min)
    road_closing = []
    for i, r in enumerate(roads):
        m = fire_run["road_closing"][r["id"]]
        if m is not None and m <= horizon_min:
            road_closing.append([2 * i, round(m, 2), closing_step(m, e4.STEP_SECONDS)])
    lat, lon = e4.IGNITIONS[ignition]
    wind = e4.WINDS[wind_name]
    return {
        "ignition": ignition,
        "wind": wind_name,
        "wind_strength": wind.strength,
        "wind_toward_deg": wind.toward_deg,
        "base_rate_m_per_min": e4.BASE_RATE_M_PER_MIN,
        "ignition_position": [lon, lat],
        "grid": {
            "rows": grid.rows,
            "cols": grid.cols,
            "cell_size_m": grid.cell_size,
            "origin": lonlat(proj, grid.x0, grid.y0),  # south-west corner of cell (0, 0)
            "cell_lon": round(grid.cell_size / proj.kx, 8),
            "cell_lat": round(grid.cell_size / proj.ky, 8),
        },
        "cells": cells,  # [row, col, minutes the fire reaches it]
        "road_closing": road_closing,  # [road id, minutes, last step a car may arrive on it]
    }


UNNAMED = {
    "residential": "a side street",
    "service": "a service road",
    "unclassified": "a side road",
}
MAJOR = {"motorway", "trunk", "primary", "secondary", "tertiary"}  # OSM highway classes
EVENT_STEPS = 2  # a fire or first-exit line stays up this many steps (90 s of model time)
JAM_MIN_CARS = 20  # the biggest hold is called a jam from this many cars


def road_label(data):
    """A road's OpenStreetMap name, joined as network.json joins it, or a plain description;
    and whether it is a main road (OSM highway class in MAJOR, or a link to one)."""
    highway = data.get("highway", "")
    highway = highway if isinstance(highway, str) else highway[0]
    major = highway.removesuffix("_link") in MAJOR
    name = data.get("name", "")
    if name:
        return (name if isinstance(name, str) else " / ".join(name)), major
    if highway.endswith("_link"):
        return "a ramp", major
    return UNNAMED.get(highway, "an unnamed road"), major


def _named(label):
    return not label.startswith(("a ", "an "))


def story(steps, meta, roads, exit_names, node_position, fire, step_seconds):
    """One line per step that says what is happening, for the map's "now" line.

    Every number in a line is read from `steps` (the timeline at that step), `meta` and `fire`;
    the browser only shows the line for the step it is at. `roads[road]` gives a road's "name",
    whether it is a "major" road, the "section" it is one direction of, and the [lon, lat] "at"
    its middle; `exit_names[node]` names an exit by the road most of its cars arrive on, and
    `node_position(node)` is a node's [lon, lat]. A line is {"text", "kind", "at"}; a jam line
    also carries the "node", "road" and "cars" it names, so a test can check them.

    What a step's line says, first match wins: the start and the end; a fire or first-exit
    event in the last EVENT_STEPS steps if a main road closed or cars first got out; the
    biggest jam if it holds at least JAM_MIN_CARS cars; any other road the fire closed; else the
    cars on the road and out so far.
    """
    n = len(steps)
    total, homes = meta["cars_at_homes"], meta["homes"]
    out_by_t, horizon_min = meta["cars_out"], meta["horizon_min"]

    closing = defaultdict(list)  # step -> roads the fire closes during it
    if fire is not None:
        for road, minutes, _last in fire["road_closing"]:
            closing[min(n - 1, math.ceil(minutes * 60 / step_seconds - 1e-9))].append(road)
    closed_sections = set()
    fire_line = {}  # step -> (line, a main road closed)
    for k in range(n):
        if not closing[k]:
            continue
        closed_sections.update(roads[r]["section"] for r in closing[k])
        ranked = sorted(
            closing[k], key=lambda r: (not roads[r]["major"], not _named(roads[r]["name"]), r)
        )
        names = list(dict.fromkeys(roads[r]["name"] for r in ranked))
        what = (
            names[0]
            if len(names) == 1
            else f"{names[0]} and {len(names) - 1} other road{'s' * (len(names) > 2)}"
        )
        so_far = len(closed_sections)
        fire_line[k] = (
            {
                "text": f"The fire closes {what}: {so_far:,} road "
                f"section{'s' * (so_far != 1)} closed so far.",
                "kind": "fire",
                "at": roads[ranked[0]]["at"],
            },
            roads[ranked[0]]["major"],
        )

    first_out = next((k for k, s in enumerate(steps) if s["out"]), None)
    lines, event = [], None
    for k, s in enumerate(steps):
        if k == 0:
            text = (
                f"The evacuation order goes out: {total:,} cars at {homes:,} homes head for the "
                f"exits. The roads can get {out_by_t:,} of them out in {horizon_min} minutes."
            )
            if fire is not None:
                wind = (
                    "in calm air" if fire["wind"] == "calm" else "with a Santa Ana wind behind it"
                )
                text += f" A fire has started in the {fire['ignition']}, {wind}."
            lines.append({"text": text, "kind": "start", "at": None})
            continue
        if k == n - 1:
            lines.append(
                {
                    "text": f"{horizon_min} minutes: {s['out']:,} of {total:,} cars are out. The "
                    f"other {s['at_home_total']:,} are still at home: the exit roads can't take "
                    "more cars in that time.",
                    "kind": "end",
                    "at": None,
                }
            )
            continue
        if k == first_out:
            exits = s["exits"]
            node = max(exits, key=lambda x: (x[1], -x[0]))[0]
            event = (
                k,
                {
                    "text": f"The first {s['out']:,} cars are out, through {len(exits)} exits "
                    f"such as {exit_names[node]}.",
                    "kind": "out",
                    "at": node_position(node),
                },
            )
        elif k in fire_line and fire_line[k][1]:
            event = (k, fire_line[k][0])
        if event is not None and k - event[0] < EVENT_STEPS:
            lines.append(event[1])
            continue
        jams = s["waiting_for"]
        if jams:
            node, road, cars = max(jams, key=lambda j: (j[2], -j[0], -j[1]))
            if cars >= JAM_MIN_CARS:
                lines.append(
                    {
                        "text": f"Biggest jam now: {cars:,} cars waiting for room on "
                        f"{roads[road]['name']}.",
                        "kind": "jam",
                        "at": node_position(node),
                        "node": node,
                        "road": road,
                        "cars": cars,
                    }
                )
                continue
        if k in fire_line:
            lines.append(fire_line[k][0])
            continue
        lines.append(
            {
                "text": f"{s['driving']:,} cars on the road"
                + (f", {s['held']:,} waiting at junctions" if s["held"] else "")
                + f" and {s['out']:,} out so far.",
                "kind": "flow",
                "at": None,
            }
        )
    return lines


def solve_scenario(scenario, solver, loaded, fires):
    """Build E4's time-expanded network for `scenario`, solve it with `solver` and read it back
    with `timeline`. Returns the expanded network, the max flow, the roads and the timeline."""
    _graph, homes, shelters, _rate, _points, _proj, roads = loaded
    key = SCENARIOS[scenario]
    fire_run = None if key is None else fires[key]
    roads_t = e4.timed_roads(roads, None if fire_run is None else fire_run["road_closing"])
    node_closing = None
    if fire_run is not None:
        node_closing = {
            v: closing_step(m, e4.STEP_SECONDS)
            for v, m in fire_run["node_closing"].items()
            if m is not None
        }
    per_home = e4.SUPPLIES[SUPPLY]
    horizon = HORIZON_MIN * 60 // e4.STEP_SECONDS
    expanded = build_time_expanded(
        roads_t,
        homes,
        shelters,
        horizon,
        e4.STEP_SECONDS,
        {h: per_home for h in homes},
        node_closing,
    )
    started = time.perf_counter()
    result = max_cars_out(expanded, SOLVERS[solver][1])
    solve_s = time.perf_counter() - started
    data = timeline(expanded, result, roads_t, unloop=UNLOOP)
    return expanded, result, roads_t, data, solve_s


def export_scenario(scenario, solver, loaded, fires, grid):
    graph, homes, shelters, rate, _points, proj, roads = loaded
    key = SCENARIOS[scenario]
    expanded, result, roads_t, data, solve_s = solve_scenario(scenario, solver, loaded, fires)
    print(f"  {scenario} / {solver}: max flow in {solve_s:.1f} s", flush=True)
    per_home = e4.SUPPLIES[SUPPLY]

    # Road i of E4's list is the snapshot's i-th edge: FlowNetwork id 2 * i in network.json.
    for step in data["steps"]:
        for field in ("entering", "on_road"):
            step[field] = [[2 * i, cars] for i, cars in step[field]]
        step["cut"] = [2 * i for i in step["cut"]]
        step["waiting_for"] = [[v, 2 * i, cars] for v, i, cars in step["waiting_for"]]
    for route in data["routes"]:
        route["legs"] = [[2 * i, a, b] for i, a, b in route["legs"]]
    capacity = {str(2 * i): c for i, c in enumerate(data["road_capacity_per_step"])}
    travel = {str(2 * i): r.travel_steps for i, r in enumerate(roads_t)}
    cut_roads = sorted({e for step in data["steps"] for e in step["cut"]})

    used = set(homes) | set(shelters)
    for step in data["steps"]:
        for field in ("at_home", "queued", "blocked"):
            used.update(node for node, _ in step[field])
    nodes = {
        str(v): [round(graph.nodes[v]["x"], DECIMALS), round(graph.nodes[v]["y"], DECIMALS)]
        for v in sorted(used)
    }
    sent = defaultdict(int)
    for route in data["routes"]:
        sent[route["home"]] += route["cars"]
    out_at = defaultdict(int)
    for route in data["routes"]:
        out_at[route["exit"]] += route["cars"]

    def position(v):
        return [round(graph.nodes[v]["x"], DECIMALS), round(graph.nodes[v]["y"], DECIMALS)]

    info = {}
    for i, r in enumerate(roads):
        u, v, edge_key = r["id"]
        name, major = road_label(graph.edges[r["id"]])
        (x1, y1), (x2, y2) = position(u), position(v)
        middle = [round((x1 + x2) / 2, DECIMALS), round((y1 + y2) / 2, DECIMALS)]
        info[2 * i] = {
            "name": name,
            "major": major,
            "section": (min(u, v), max(u, v), edge_key),
            "at": middle,
        }

    # An exit is named after the road most of its cars arrive by (or any named road into it).
    arrive_by = defaultdict(lambda: defaultdict(int))
    for route in data["routes"]:
        if route["legs"]:
            arrive_by[route["exit"]][route["legs"][-1][0]] += route["cars"]
    exit_names = {}
    for x in shelters:
        into = sorted(arrive_by[x].items(), key=lambda rc: (-rc[1], rc[0]))
        named = [info[r]["name"] for r, _ in into if _named(info[r]["name"])]
        exit_names[x] = (
            named[0] if named else info[into[0][0]]["name"] if into else "a boundary road"
        )

    solver_label = SOLVERS[solver][0]
    fire_label = "No fire" if key is None else f"Fire in the {key[0]}, {WIND_LABELS[key[1]]}"
    fire = (
        None
        if key is None
        else fire_data(grid, proj, fires[key], key[0], key[1], roads, HORIZON_MIN)
    )
    meta = {
        "generated_by": "experiments/export_app_timeline.py",
        "scenario": scenario,
        "solver": solver,
        "label": f"{fire_label} ({solver_label})",
        "fire_label": fire_label,
        "solver_label": solver_label,
        "model": "src/evac/time_expanded.py, built as in E4 (experiments/e4_fire_cost.py)",
        "algorithm": f"{solver_label} (src/evac/), decomposed by src/evac/decompose.py, "
        "minimum cut by src/evac/min_cut.py",
        "step_seconds": e4.STEP_SECONDS,
        "horizon_steps": expanded.horizon,
        "horizon_min": HORIZON_MIN,
        "cars_per_home": per_home,
        "homes": len(homes),
        "shelters": len(shelters),
        "cars_at_homes": per_home * len(homes),
        "cars_out": result.value,
        "routes": data["paths"],
        "cut_capacity": data["cut_capacity"],
        "cut_road_copies": sum(len(step["cut"]) for step in data["steps"]),
        "cut_roads": len(cut_roads),
        "cut_homes": len(data["cut_homes"]),
        "homes_sending": sum(1 for h in homes if sent[h]),
        "layer1_rate_cars_per_hour": rate,
        "rate_x_T": rate * HORIZON_MIN // 60,
        "nodes": expanded.num_nodes,
        "edges": expanded.num_edges,
        "augmenting_paths": result.augmenting_paths,
        "loops_replaced_by_waits": data["loops_replaced"],
        "routes_with_loops": data["routes_unlooped"],
    }
    lines = story(data["steps"], meta, info, exit_names, position, fire, e4.STEP_SECONDS)
    return {
        "meta": meta,
        "story": lines,
        "steps": data["steps"],
        "routes": data["routes"],
        "roads": {"capacity_per_step": capacity, "travel_steps": travel, "cut": cut_roads},
        "homes": [[h, per_home, sent[h]] for h in homes],  # [node, cars there, cars it sends]
        "cut_homes": data["cut_homes"],
        "shelters": [[x, out_at[x]] for x in shelters],  # [node, cars out through it by T]
        "nodes": nodes,
        "fire": fire,
    }


def export(scenarios=None, solvers=None, output_dir=OUTPUT_DIR):
    """Export every pair of `scenarios` and `solvers` (all by default), and the index of what
    is in `output_dir`. Returns the paths written."""
    scenarios = list(SCENARIOS) if scenarios is None else scenarios
    solvers = list(SOLVERS) if solvers is None else solvers
    loaded = e4.load_network()
    _graph, _homes, _shelters, _rate, points, proj, roads = loaded
    grid = e4.fire_grid(points)
    fires = e4.run_fires(grid, proj, points, roads)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for scenario in scenarios:
        for solver in solvers:
            data = export_scenario(scenario, solver, loaded, fires, grid)
            path = scenario_file(scenario, solver, output_dir)
            path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
            meta = data["meta"]
            print(
                f"{meta['label']}: {meta['cars_out']} of {meta['cars_at_homes']} cars out by "
                f"{meta['horizon_min']} min, {meta['routes']} routes, min cut "
                f"{meta['cut_capacity']} ({meta['cut_road_copies']} road copies on "
                f"{meta['cut_roads']} roads, {meta['cut_homes']} homes); "
                f"{path.name} ({path.stat().st_size / 1024:.0f} KB)",
                flush=True,
            )
            written.append(path)
    write_index(output_dir)
    return written


def write_index(output_dir=OUTPUT_DIR):
    """results/app/timelines.json: the scenarios on disk, in SCENARIOS and SOLVERS order, for the
    app's scenario picker."""
    output_dir = Path(output_dir)
    entries = []
    for scenario in SCENARIOS:
        for solver in SOLVERS:
            path = scenario_file(scenario, solver, output_dir)
            if path.exists():
                meta = json.loads(path.read_text(encoding="utf-8"))["meta"]
                entries.append(
                    {
                        "file": path.name,
                        "scenario": scenario,
                        "solver": solver,
                        "fire_label": meta["fire_label"],
                        "solver_label": meta["solver_label"],
                        "cars_out": meta["cars_out"],
                    }
                )
    index = output_dir / INDEX
    text = json.dumps({"timelines": entries}, indent=1) + "\n"
    index.write_text(text, encoding="utf-8", newline="\n")  # LF on Windows too
    return index


def main():
    print(f"Timeline export on commit {e4.git_commit()}")
    export()
    return 0


if __name__ == "__main__":
    sys.exit(main())
