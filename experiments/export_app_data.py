"""Export the max flow, the min cut and the car routes on the real network for the map app.

Issue #36, layer 3 (plan Scope and D15). One command:

    python experiments/export_app_data.py

It builds the baseline evacuation network (experiments/evacuation_network.py: 785 home
intersections joined to s, 33 boundary exits joined to t), runs our own Edmonds-Karp, finds the
minimum cut and decomposes the max flow into home-to-exit paths (src/evac/decompose.py), then
writes results/app/network.json: every road with its geometry from the OpenStreetMap snapshot,
capacity, flow and whether it is on the minimum cut; the homes and exits with the cars per hour
the flow sends from and to each; and the paths with the cars per hour each carries.

Every number in the file comes from src/evac/, except the animation timing for the map's moving
cars (see `car_animation`), which only sets how fast the dots move on screen. Layer 1 has no
travel times, so the animation is not a travel-time model, and the app says so.
"""

import json
import math
import sys
from pathlib import Path

import osmnx as ox

try:
    from experiments.evacuation_network import ROAD_DATA, build_evacuation_network
except ModuleNotFoundError as exc:
    if exc.name != "experiments":
        raise
    from evacuation_network import ROAD_DATA, build_evacuation_network

from evac.decompose import decompose_flow
from evac.edmonds_karp import edmonds_karp
from evac.min_cut import min_cut

OUTPUT = Path(__file__).resolve().parents[1] / "results" / "app" / "network.json"

# Animation only (see the module docstring): how the moving dots are drawn, not what they mean.
DISPLAY_METRES_PER_SECOND = 60  # every dot moves at this on-screen speed
CARS_PER_DOT = 100  # one dot stands for about this many cars per hour of a path's flow
PERIOD_SECONDS = 16.0  # each path sends its dots out evenly once per period, then repeats
DECIMALS = 5  # coordinates rounded to about one metre, to keep the file small


def road_geometry(graph, u, v, data):
    """The road's points from u to v as [lon, lat] pairs."""
    if "geometry" in data:
        coords = list(data["geometry"].coords)
        start = (graph.nodes[u]["x"], graph.nodes[u]["y"])
        end = (graph.nodes[v]["x"], graph.nodes[v]["y"])
        if math.dist(coords[0], end) < math.dist(coords[0], start):
            coords.reverse()
    else:
        coords = [(graph.nodes[w]["x"], graph.nodes[w]["y"]) for w in (u, v)]
    return [[round(x, DECIMALS), round(y, DECIMALS)] for x, y in coords]


def metres_between(a, b):
    """Distance in metres between two [lon, lat] points, flat-earth approximation (fine at a
    few kilometres, and only used to pace the animation)."""
    lat = math.radians((a[1] + b[1]) / 2)
    dx = math.radians(b[0] - a[0]) * math.cos(lat) * 6_371_000
    dy = math.radians(b[1] - a[1]) * 6_371_000
    return math.hypot(dx, dy)


def car_animation(coords, amount, index):
    """Timestamps (display seconds) for each point of a path, and the start offsets of its dots
    within one period. Deterministic: the same path always gets the same dots."""
    timestamps, total = [0.0], 0.0
    for a, b in zip(coords, coords[1:], strict=False):
        total += metres_between(a, b) / DISPLAY_METRES_PER_SECOND
        timestamps.append(round(total, 2))
    dots = max(1, round(amount / CARS_PER_DOT))
    phase = (index * 0.618034) % 1  # golden-ratio spacing, so paths don't start in step
    offsets = [round((j + phase) * PERIOD_SECONDS / dots, 2) for j in range(dots)]
    return timestamps, offsets


def export(output=OUTPUT):
    graph = ox.load_graphml(ROAD_DATA)
    network, s, t = build_evacuation_network()

    # build_evacuation_network adds the roads in graph.edges order, so the i-th road has id 2i.
    edge_of = {}
    for i, (u, v, key, data) in enumerate(graph.edges(keys=True, data=True)):
        e = 2 * i
        if (network.tail(e), network.head(e)) != (u, v) or network.is_terminal_edge(e):
            raise RuntimeError("road ids no longer follow the snapshot's edge order")
        edge_of[e] = (u, v, key, data)
    if len(edge_of) != sum(1 for _ in network.roads()):
        raise RuntimeError("the network has roads that aren't in the snapshot")

    max_flow = edmonds_karp(network, s, t)
    cut = min_cut(network, max_flow, s)
    decomposition = decompose_flow(network, s, t, max_flow.flow)
    on_cut = set(cut.cut_edges)

    def point(node):
        return [round(graph.nodes[node]["x"], DECIMALS), round(graph.nodes[node]["y"], DECIMALS)]

    roads, geometry = [], {}
    for e, (u, v, _key, data) in edge_of.items():
        geometry[e] = road_geometry(graph, u, v, data)
        highway = data.get("highway", "")
        name = data.get("name", "")
        roads.append(
            {
                "id": e,
                "from": u,
                "to": v,
                "name": name if isinstance(name, str) else " / ".join(name),
                "highway": highway if isinstance(highway, str) else highway[0],
                "capacity": network.capacity(e),
                "flow": max_flow.flow[e],
                "min_cut": e in on_cut,
                "path": geometry[e],
            }
        )
    # Draw order: empty roads first, then roads with flow, then the minimum cut on top.
    roads.sort(key=lambda r: (r["min_cut"], r["flow"] > 0))

    homes, exits = [], []
    for e in network.edges():
        if not network.is_terminal_edge(e):
            continue
        u, v = network.tail(e), network.head(e)
        if u == s:
            homes.append({"node": v, "position": point(v), "cars_per_hour": max_flow.flow[e]})
        else:
            exits.append({"node": u, "position": point(u), "cars_per_hour": max_flow.flow[e]})

    paths = []
    ordered = sorted(decomposition.paths, key=lambda p: -p.amount)
    for index, p in enumerate(ordered):
        road_ids = p.edges[1:-1]  # drop s -> home and exit -> t
        coords = []
        for e in road_ids:
            coords.extend(geometry[e] if not coords else geometry[e][1:])
        timestamps, offsets = car_animation(coords, p.amount, index)
        paths.append(
            {
                "home": p.nodes[1],
                "exit": p.nodes[-2],
                "cars_per_hour": p.amount,
                "roads": road_ids,
                "path": coords,
                "timestamps": timestamps,
                "car_offsets": offsets,
            }
        )

    data = {
        "meta": {
            "generated_by": "experiments/export_app_data.py",
            "road_data": "data/palisades_roads_snapshot.graphml (OpenStreetMap, ODbL)",
            "capacity_scenario": "baseline",
            "algorithm": "Edmonds-Karp (src/evac/edmonds_karp.py)",
            "units": "cars per hour",
            "max_flow": max_flow.value,
            "min_cut_capacity": cut.capacity,
            "min_cut_roads": len(cut.cut_edges),
            "roads": len(roads),
            "roads_with_flow": sum(1 for r in roads if r["flow"] > 0),
            "homes": len(homes),
            "exits": len(exits),
            "paths": len(decomposition.paths),
            "cycles_removed": len(decomposition.cycles),
            "cycle_flow_removed": sum(c.amount for c in decomposition.cycles),
            "animation": {
                "note": "Display pacing only; layer 1 computes no travel times.",
                "display_metres_per_second": DISPLAY_METRES_PER_SECOND,
                "cars_per_dot": CARS_PER_DOT,
                "period_seconds": PERIOD_SECONDS,
            },
        },
        "roads": roads,
        "homes": homes,
        "exits": exits,
        "paths": paths,
        # Layer 2 hook: the fire model (issues #31-#33) adds its burn times and closed roads here.
        "fire": None,
    }

    if decomposition.value != max_flow.value:
        raise RuntimeError("the paths don't add up to the max flow")

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    return data["meta"], output


def main():
    meta, output = export()
    size_kb = output.stat().st_size / 1024
    print(f"Wrote {output} ({size_kb:.0f} KB)")
    for key in ("max_flow", "min_cut_capacity", "min_cut_roads", "paths", "cycles_removed"):
        print(f"  {key}: {meta[key]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
