"""E4: how much does the fire cost, against layer 1's rate x time? (issue #33, hypothesis H4)

Run from the repository root:

    python experiments/e4_fire_cost.py
    python experiments/e4_fire_cost.py --plot-only   # redraw e4_cars_out from the CSV, no rerun

On the Pacific Palisades network (the committed snapshot, the 785 homes and 33 shelters of
`evacuation_network.py`), for each horizon T it records the most cars that reach a shelter by T
(max flow on the time-expanded network, src/evac/time_expanded.py), with no fire and with fires
from fixed ignition points under fixed winds (src/evac/fire.py), next to layer 1's rate x T and
the homes that can reach a shelter at all. Everything is deterministic: the ignition points,
winds and horizons below are fixed, and nothing is random, so no seed is needed.

Writes to results/e4/:

- e4_fire_cost.csv: one row per (fire scenario, supply, horizon): cars out, the two H4 bounds,
  the expanded network's size, and the max flow's work and time.
- e4_travel_times.csv: how much rounding travel times up to whole steps lengthens each home's
  shortest route to a shelter.
- e4_road_closing.csv: each road's closing time in minutes under each fire (empty: never).
- e4_cars_out.png and .svg: cars out against T, with and without the fire, and rate x T as a
  line (the SVG is the copy the report uses).
- e4_fire_maps.png: the fire's arrival times and the roads closed by the longest horizon.

The modelling parameters (step, speeds, spread rate, wind strength, supply) are illustrative
choices, not calibrated values; findings.md lists them with the results.
"""

import csv
import math
import platform
import subprocess
import sys
import time
from pathlib import Path

import osmnx as ox

from evac.edmonds_karp import edmonds_karp
from evac.fire import Grid, Wind, fire_arrival_times, road_closing_times
from evac.ford_fulkerson import ford_fulkerson
from evac.time_expanded import (
    TimedRoad,
    build_time_expanded,
    closing_step,
    homes_that_can_get_out,
    max_cars_out,
    per_step_capacity,
    travel_steps,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evacuation_network  # noqa: E402

RESULTS = Path(__file__).resolve().parents[1] / "results" / "e4"

# Time. 45 s steps make every road capacity in the snapshot (multiples of 800 cars per hour) a
# whole number of cars per step (10 per 800), so per-step capacities lose nothing to rounding.
STEP_SECONDS = 45
HORIZONS_MIN = (3, 6, 12, 18, 24)  # longer horizons take too long to solve (findings.md)

# Speeds. OSM's maxspeed where the road has one; otherwise an assumed limit by road type
# (25 mph is California's prima facie limit in residence districts; the others are our guesses).
DEFAULT_MPH = {
    "residential": 25,
    "unclassified": 25,
    "tertiary": 30,
    "tertiary_link": 30,
    "secondary": 35,
    "secondary_link": 35,
    "primary": 40,
    "trunk": 45,
    "trunk_link": 45,
}
MPS_PER_MPH = 0.44704

# The fire. 100 m cells over the road network's bounding box plus a 500 m margin.
CELL_SIZE_M = 100.0
MARGIN_M = 500.0
BASE_RATE_M_PER_MIN = 40.0  # spread rate in still air
IGNITIONS = {  # (latitude, longitude)
    "north": (34.060, -118.530),  # the hills just north of the homes
    "east": (34.042, -118.500),  # about 500 m west of the eastern exits
    "west": (34.045, -118.550),  # about 600 m east of the western exits
}
WINDS = {
    "calm": Wind(0.0, 0.0),
    # Santa Ana: blowing from the north-east, towards the south-west (bearing 225).
    "santa_ana": Wind(0.8, 225.0),
}

# Households aren't modelled (plan Q10). "unlimited" lets every home send any number of cars, so
# only the roads limit the count; "10_per_home" assumes 10 cars at each of the 785 homes.
SUPPLIES = {"unlimited": None, "10_per_home": 10}

EARTH_RADIUS_M = 6_371_000.0


def git_commit():
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def speed_mph(data):
    maxspeed = data.get("maxspeed")
    if isinstance(maxspeed, list):
        maxspeed = maxspeed[0]
    if maxspeed:
        return float(str(maxspeed).split()[0])
    road_type = data.get("highway", "unclassified")
    if isinstance(road_type, list):
        road_type = road_type[0]
    return DEFAULT_MPH.get(road_type, 25)


class Projection:
    """Latitude and longitude to metres east and north of the network's centre (equirectangular;
    accurate to well under a metre across a few kilometres)."""

    def __init__(self, lats, lons):
        self.lat0 = sum(lats) / len(lats)
        self.lon0 = sum(lons) / len(lons)
        self.kx = EARTH_RADIUS_M * math.cos(math.radians(self.lat0)) * math.pi / 180
        self.ky = EARTH_RADIUS_M * math.pi / 180

    def __call__(self, lat, lon):
        return ((lon - self.lon0) * self.kx, (lat - self.lat0) * self.ky)


def load_network():
    """The road graph, its homes and shelters, layer 1's rate, and each road's polyline in metres,
    capacity, length and speed."""
    net, s, t = evacuation_network.build_evacuation_network()
    homes = [net.head(e) for e in net.out_edges(s) if not net.is_reverse(e)]
    # At t, the residual list holds the reverse edges of the shelter -> t roads.
    shelters = [net.head(e) for e in net.out_edges(t) if net.is_reverse(e)]
    rate = edmonds_karp(net, s, t).value

    graph = ox.load_graphml(evacuation_network.ROAD_DATA)
    proj = Projection(
        [d["y"] for _, d in graph.nodes(data=True)], [d["x"] for _, d in graph.nodes(data=True)]
    )
    points = {v: proj(d["y"], d["x"]) for v, d in graph.nodes(data=True)}
    roads = []
    for u, v, key, d in graph.edges(keys=True, data=True):
        geometry = d.get("geometry")
        if geometry is not None:
            polyline = [proj(lat, lon) for lon, lat in geometry.coords]
        else:
            polyline = [points[u], points[v]]
        roads.append(
            {
                "id": (u, v, key),
                "polyline": polyline,
                "capacity": int(d["capacity"]),
                "length_m": float(d["length"]),
                "speed_mps": speed_mph(d) * MPS_PER_MPH,
            }
        )
    return graph, homes, shelters, rate, points, proj, roads


def shortest_to_shelters(nodes, roads, shelters, weight):
    """Shortest time from every node to its nearest shelter under `weight(road)`, by a
    reverse Dijkstra (plain list scan: a few hundred nodes, run once, outside any timing)."""
    into = {v: [] for v in nodes}
    for r in roads:
        u, v, _ = r["id"]
        into[v].append((u, weight(r)))
    dist = {v: math.inf for v in nodes}
    for x in shelters:
        dist[x] = 0.0
    done = set()
    while True:
        v = min((n for n in nodes if n not in done), key=lambda n: dist[n], default=None)
        if v is None or math.isinf(dist[v]):
            return dist
        done.add(v)
        for u, w in into[v]:
            if dist[v] + w < dist[u]:
                dist[u] = dist[v] + w


def travel_time_rounding(graph, homes, shelters, roads):
    """Each home's free-flow time to its nearest shelter, exactly and in whole steps."""
    nodes = list(graph.nodes)
    exact = shortest_to_shelters(nodes, roads, shelters, lambda r: r["length_m"] / r["speed_mps"])
    steps = shortest_to_shelters(
        nodes,
        roads,
        shelters,
        lambda r: travel_steps(r["length_m"], r["speed_mps"], STEP_SECONDS) * STEP_SECONDS,
    )
    return [{"home": h, "exact_s": exact[h], "stepped_s": steps[h]} for h in homes]


def fire_grid(points):
    xs = [p[0] for p in points.values()]
    ys = [p[1] for p in points.values()]
    corners = [(min(xs) - MARGIN_M, min(ys) - MARGIN_M), (max(xs) + MARGIN_M, max(ys) + MARGIN_M)]
    return Grid.covering(corners, CELL_SIZE_M)


def run_fires(grid, proj, points, roads):
    """Each (ignition, wind) scenario's fire, its roads' and intersections' closing times."""
    fires = {}
    polylines = {r["id"]: r["polyline"] for r in roads}
    node_points = {v: [p] for v, p in points.items()}
    for ignition, (lat, lon) in IGNITIONS.items():
        cell = grid.cell_of(proj(lat, lon))
        for wind_name, wind in WINDS.items():
            started = time.perf_counter()
            fire = fire_arrival_times(grid, [cell], wind, BASE_RATE_M_PER_MIN)
            elapsed = time.perf_counter() - started
            fires[(ignition, wind_name)] = {
                "fire": fire,
                "cell": cell,
                "seconds": elapsed,
                "road_closing": road_closing_times(grid, fire, polylines),
                "node_closing": road_closing_times(grid, fire, node_points),
            }
    return fires


def timed_roads(roads, road_closing=None):
    out = []
    for r in roads:
        closes = None if road_closing is None else road_closing[r["id"]]
        u, v, _ = r["id"]
        out.append(
            TimedRoad(
                u,
                v,
                r["capacity"],
                travel_steps(r["length_m"], r["speed_mps"], STEP_SECONDS),
                closing_step(closes, STEP_SECONDS),
            )
        )
    return out


def solve(roads_t, homes, shelters, horizon, supply, node_closing, solver):
    started = time.perf_counter()
    expanded = build_time_expanded(
        roads_t, homes, shelters, horizon, STEP_SECONDS, supply, node_closing
    )
    built = time.perf_counter()
    result = max_cars_out(expanded, solver)
    solved = time.perf_counter()
    return expanded, result, built - started, solved - built


def run(fires, homes, shelters, rate, roads):
    rows = []
    scenarios = [("none", "none", None)] + [
        (ignition, wind, data) for (ignition, wind), data in fires.items()
    ]
    for ignition, wind, data in scenarios:
        roads_t = timed_roads(roads, None if data is None else data["road_closing"])
        node_closing = None
        if data is not None:
            node_closing = {
                v: closing_step(m, STEP_SECONDS)
                for v, m in data["node_closing"].items()
                if m is not None
            }
        for supply_name, per_home in SUPPLIES.items():
            supply = None if per_home is None else {h: per_home for h in homes}
            for minutes in HORIZONS_MIN:
                horizon = minutes * 60 // STEP_SECONDS
                solvers = [("ford_fulkerson", ford_fulkerson)]
                if ignition == "none":  # time both on the no-fire network, to pick the faster
                    solvers.append(("edmonds_karp", edmonds_karp))
                for solver_name, solver in solvers:
                    expanded, result, build_s, solve_s = solve(
                        roads_t, homes, shelters, horizon, supply, node_closing, solver
                    )
                    can_get_out = homes_that_can_get_out(expanded)
                    row = {
                        "ignition": ignition,
                        "wind": wind,
                        "supply": supply_name,
                        "horizon_min": minutes,
                        "horizon_steps": horizon,
                        "solver": solver_name,
                        "cars_out": result.value,
                        "rate_x_T": rate * minutes // 60,
                        "homes_can_get_out": len(can_get_out),
                        "supply_bound": "" if per_home is None else per_home * len(can_get_out),
                        "roads_closed_by_T": ""
                        if data is None
                        else sum(
                            1
                            for m in data["road_closing"].values()
                            if m is not None and m <= minutes
                        ),
                        "nodes": expanded.num_nodes,
                        "edges": expanded.num_edges,
                        "road_copies": expanded.road_copies,
                        "holdover_edges": expanded.holdover_edges,
                        "augmenting_paths": result.augmenting_paths,
                        "edges_scanned": result.edges_scanned,
                        "build_s": round(build_s, 3),
                        "solve_s": round(solve_s, 3),
                    }
                    rows.append(row)
                    print(
                        f"{ignition:>6} {wind:>9} {supply_name:>11} T={minutes:>3} min "
                        f"{solver_name:>14}: {result.value:>6} cars (rate x T {row['rate_x_T']}), "
                        f"{expanded.num_edges} edges, {solve_s:.1f} s",
                        flush=True,
                    )
    return rows


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plot_cars_out(rows, rate):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=False)
    horizons = list(HORIZONS_MIN)
    for ax, supply_name in zip(axes, SUPPLIES, strict=True):
        ax.plot(horizons, [rate * m / 60 for m in horizons], "k--", label="layer 1 rate × T")
        if SUPPLIES[supply_name] is not None:
            bound = [
                next(
                    r["supply_bound"]
                    for r in rows
                    if r["ignition"] == "none" and r["supply"] == supply_name
                    and r["horizon_min"] == m
                )
                for m in horizons
            ]
            ax.plot(horizons, bound, "k:", label="cars at homes that can reach a shelter")
        scenarios = sorted({(r["ignition"], r["wind"]) for r in rows})
        scenarios.sort(key=lambda s: s != ("none", "none"))
        for ignition, wind in scenarios:
            values = [
                next(
                    r["cars_out"]
                    for r in rows
                    if (r["ignition"], r["wind"], r["supply"], r["horizon_min"])
                    == (ignition, wind, supply_name, m)
                )
                for m in horizons
            ]
            label = "no fire" if ignition == "none" else f"fire: {ignition}, {wind}"
            style = {"linewidth": 2.5, "color": "black"} if ignition == "none" else {}
            ax.plot(horizons, values, marker="o", markersize=3, label=label, **style)
        title = "unlimited cars per home" if SUPPLIES[supply_name] is None else (
            f"{SUPPLIES[supply_name]} cars per home (assumed)"
        )
        ax.set_title(f"Cars out by T: {title}")
        ax.set_xlabel("horizon T (minutes)")
        ax.set_ylabel("cars at a shelter by T")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7)
    fig.suptitle(f"E4: Pacific Palisades, {STEP_SECONDS} s steps")
    fig.tight_layout()
    fig.savefig(RESULTS / "e4_cars_out.png", dpi=150)
    fig.savefig(RESULTS / "e4_cars_out.svg")
    plt.close(fig)


def plot_fire_maps(grid, fires, roads):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    last = HORIZONS_MIN[-1]
    keys = list(fires)
    fig, axes = plt.subplots(
        len(WINDS), len(IGNITIONS), figsize=(4.2 * len(IGNITIONS), 4 * len(WINDS))
    )
    for ax, key in zip(axes.flat, sorted(keys, key=lambda k: (list(WINDS).index(k[1]), k[0])),
                       strict=True):
        data = fires[key]
        image = [
            [
                t if (t := data["fire"].time((r, c))) <= last else math.nan
                for c in range(grid.cols)
            ]
            for r in range(grid.rows)
        ]
        extent = (grid.x0, grid.x0 + grid.cols * grid.cell_size,
                  grid.y0, grid.y0 + grid.rows * grid.cell_size)
        shown = ax.imshow(image, origin="lower", extent=extent, cmap="YlOrRd_r", vmin=0,
                          vmax=last, alpha=0.6)
        for r in roads:
            closes = data["road_closing"][r["id"]]
            closed = closes is not None and closes <= last
            xs, ys = zip(*r["polyline"], strict=True)
            ax.plot(xs, ys, color="darkred" if closed else "grey",
                    linewidth=1.0 if closed else 0.5)
        cx, cy = grid.center(data["cell"])
        ax.plot(cx, cy, "w*", markersize=12, markeredgecolor="black")
        ax.set_title(
            f"fire: {key[0]}, {key[1]}\ndark red: roads closed by {last} min", fontsize=9
        )
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
    fig.colorbar(shown, ax=axes, shrink=0.6, label=f"fire arrival (minutes; blank: after {last})")
    fig.savefig(RESULTS / "e4_fire_maps.png", dpi=130)
    plt.close(fig)


def plot_from_csv():
    """Redraw the cars-out plot from the committed e4_fire_cost.csv, without rerunning E4."""
    with open(RESULTS / "e4_fire_cost.csv", newline="") as file:
        rows = list(csv.DictReader(file))
    for r in rows:
        for key in ("horizon_min", "cars_out", "rate_x_T", "supply_bound"):
            r[key] = int(r[key]) if r[key] else None
    first = rows[0]
    rate = first["rate_x_T"] * 60 // first["horizon_min"]
    plot_cars_out(rows, rate)
    print(f"redrew {RESULTS / 'e4_cars_out.png'} and .svg from e4_fire_cost.csv")


def main():
    if "--plot-only" in sys.argv[1:]:
        plot_from_csv()
        return
    RESULTS.mkdir(parents=True, exist_ok=True)
    print(f"E4 on commit {git_commit()}, Python {platform.python_version()}, {platform.platform()}")
    graph, homes, shelters, rate, points, proj, roads = load_network()
    print(f"{len(homes)} homes, {len(shelters)} shelters, layer 1 rate {rate} cars/hour")
    per_step = sorted({per_step_capacity(r["capacity"], STEP_SECONDS) for r in roads})
    print(f"per-step capacities: {per_step} cars per {STEP_SECONDS} s step")

    rounding = travel_time_rounding(graph, homes, shelters, roads)
    write_csv(RESULTS / "e4_travel_times.csv", rounding)

    grid = fire_grid(points)
    print(f"fire grid {grid.rows} x {grid.cols} = {grid.num_cells} cells of {CELL_SIZE_M:.0f} m")
    fires = run_fires(grid, proj, points, roads)
    for (ignition, wind), data in fires.items():
        f = data["fire"]
        print(
            f"fire {ignition}/{wind}: {len(f.arrival)} cells, {f.heap_operations} heap ops "
            f"({f.inserts} insert, {f.extract_mins} extract-min, {f.decrease_keys} decrease-key), "
            f"{data['seconds'] * 1000:.0f} ms"
        )
    with open(RESULTS / "e4_road_closing.csv", "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["u", "v", "key", *(f"{i}_{w}" for i, w in fires)])
        for r in roads:
            closing = [fires[k]["road_closing"][r["id"]] for k in fires]
            writer.writerow([*r["id"], *("" if c is None else round(c, 2) for c in closing)])
    write_csv(
        RESULTS / "e4_fire.csv",
        [
            {
                "ignition": i,
                "wind": w,
                "ignition_cell": f"{d['cell'][0]} {d['cell'][1]}",
                "cells": grid.num_cells,
                "inserts": d["fire"].inserts,
                "extract_mins": d["fire"].extract_mins,
                "decrease_keys": d["fire"].decrease_keys,
                "heap_swaps": d["fire"].swaps,
                "relaxations": d["fire"].relaxations,
                "dijkstra_ms": round(d["seconds"] * 1000, 1),
                **{
                    f"roads_closed_by_{m}min": sum(
                        1 for c in d["road_closing"].values() if c is not None and c <= m
                    )
                    for m in HORIZONS_MIN
                },
            }
            for (i, w), d in fires.items()
        ],
    )

    rows = run(fires, homes, shelters, rate, roads)
    write_csv(RESULTS / "e4_fire_cost.csv", rows)
    plot_cars_out(rows, rate)
    plot_fire_maps(grid, fires, roads)
    print(f"wrote {RESULTS}")


if __name__ == "__main__":
    main()
