import os
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

import networkx as nx
import osmnx as ox
from requests.exceptions import ConnectionError, Timeout

try:
    from experiments.road_capacity import assign_capacity
except ModuleNotFoundError as exc:
    if exc.name != "experiments":
        raise
    from road_capacity import assign_capacity

# Location we want to study
place = "Pacific Palisades, Los Angeles, California, USA"


# Approximate center of Pacific Palisades
center = (34.0481, -118.5269)

ox.settings.overpass_url = os.environ.get(
    "OVERPASS_URL",
    "https://overpass-api.de/api",
)

ox.settings.requests_timeout = int(
    os.environ.get("OVERPASS_TIMEOUT", "180")
)

if ox.settings.requests_timeout <= 0:
    raise ValueError("OVERPASS_TIMEOUT must be a positive integer")

OVERPASS_DEADLINE = int(
    os.environ.get("OVERPASS_DEADLINE", "600")
)

if OVERPASS_DEADLINE <= 0:
    raise ValueError("OVERPASS_DEADLINE must be a positive integer")

def download_roads(center, distance=3000):
    """Download roads with limited retries for connection failures."""
    max_attempts = 3

    for attempt in range(1, max_attempts + 1):
        try:
            return ox.graph_from_point(
                center,
                dist=distance,
                network_type="drive",
            )
        except (ConnectionError, Timeout) as exc:
            if attempt == max_attempts:
                raise RuntimeError(
                    f"Overpass download failed after {max_attempts} attempts "
                    f"using {ox.settings.overpass_url}. "
                    "Existing E1-E3 experiments can use "
                    "data/palisades_roads_snapshot.graphml offline."
                ) from exc

            delay = 10 * (2 ** (attempt - 1))
            print(
                f"Download attempt {attempt}/{max_attempts} failed: {exc}. "
                f"Retrying in {delay} seconds."
            )
            time.sleep(delay)

def download_roads_with_deadline(center, distance=3000):
    """Run the road download in a subprocess with an overall deadline."""
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "roads.graphml"

        worker_code = (
            "import sys; "
            "from experiments import fetch_roads as f; "
            "center = (float(sys.argv[1]), float(sys.argv[2])); "
            "graph = f.download_roads(center, int(sys.argv[3])); "
            "f.ox.save_graphml(graph, filepath=sys.argv[4])"
        )

        command = [
            sys.executable,
            "-c",
            worker_code,
            str(center[0]),
            str(center[1]),
            str(distance),
            str(output),
        ]

        try:
            subprocess.run(
                command,
                check=True,
                timeout=OVERPASS_DEADLINE,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"Overpass download exceeded the "
                f"{OVERPASS_DEADLINE}-second deadline. "
                "Existing E1-E3 experiments can use "
                "data/palisades_roads_snapshot.graphml offline."
            ) from exc
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(
                "Overpass download process failed. "
                "Existing E1-E3 experiments can use "
                "data/palisades_roads_snapshot.graphml offline."
            ) from exc

        return ox.load_graphml(output)


def assign_network_capacities(graph):
    """Assign and validate estimated capacities for every road edge."""
    for _u, _v, _key, data in graph.edges(keys=True, data=True):
        data["capacity"] = assign_capacity(data)

    capacities = [
        data["capacity"]
        for _u, _v, _key, data in graph.edges(keys=True, data=True)
    ]

    assert len(capacities) == graph.number_of_edges()
    assert all(isinstance(c, int) and c > 0 for c in capacities)

    print("\nNETWORK CAPACITY RESULTS")
    print("Road edges processed:", len(capacities))
    print("Minimum capacity:", min(capacities))
    print("Maximum capacity:", max(capacities))
    print("All capacities are positive integers!")


def find_boundary_crossings(graph, larger_graph, bbox):
    """Find outbound boundary connections accessible in the retained graph."""
    west, south, east, north = bbox

    crossings = []

    for node in sorted(set(graph.nodes) & set(larger_graph.nodes)):
        if graph.in_degree(node) == 0:
            continue

        for neighbor in larger_graph.successors(node):
            if neighbor in graph:
                continue

            data = larger_graph.nodes[neighbor]

            if (
                west <= data["x"] <= east
                and south <= data["y"] <= north
            ):
                continue

            crossings.append((node, neighbor))

    return crossings


def distance_from_center(node, graph, center_lat, center_lon):
    """Estimate a node's distance from the study-area center in meters."""
    lat = graph.nodes[node]["y"]
    lon = graph.nodes[node]["x"]

    north_south = (lat - center_lat) * 111_000
    east_west = (lon - center_lon) * 92_000

    return (north_south**2 + east_west**2)**0.5

def save_network(graph):
    """Save the downloaded road network as a GraphML file."""
    output = Path("data/raw")
    output.mkdir(parents=True, exist_ok=True)

    ox.save_graphml(
        graph,
        filepath=output / "palisades_roads.graphml",
    )

    print("Road network saved successfully!")

def main():
    """Download, analyze, and save the Pacific Palisades road network."""
    G = download_roads_with_deadline(center)

    # Count intersections and road connections
    print("Number of nodes:", len(G.nodes))
    print("Number of edges:", len(G.edges))

    print("\nSample road attributes:")
    for _u, _v, _key, data in list(G.edges(keys=True, data=True))[:5]:
        print(data)

    # Count roads with and without lane information
    with_lanes = 0
    without_lanes = 0

    for _u, _v, _key, data in G.edges(keys=True, data=True):
        if "lanes" in data:
            with_lanes += 1
        else:
            without_lanes += 1

    print("\nLANE INFORMATION")
    print("Road edges with lane data:", with_lanes)
    print("Road edges missing lane data:", without_lanes)

    # Count road types that are missing lane information
    missing_by_type = Counter()

    for _u, _v, _key, data in G.edges(keys=True, data=True):
        if "lanes" not in data:
            road_type = data.get("highway", "unknown")

            if isinstance(road_type, list):
                road_type = road_type[0]

            missing_by_type[road_type] += 1

    print("\nMISSING LANES BY ROAD TYPE")

    for road_type, count in missing_by_type.most_common():
        print(road_type, ":", count)
    # Inspect lane counts and road directions

    lane_examples = Counter()
    oneway_counts = Counter()

    for _u, _v, _key, data in G.edges(keys=True, data=True):
        road_type = data.get("highway", "unknown")
        lanes = data.get("lanes", "missing")
        oneway = data.get("oneway", False)

        lane_examples[str(lanes)] += 1
        oneway_counts[str(oneway)] += 1

    print("\nLANE VALUE DISTRIBUTION")
    for lanes, count in lane_examples.most_common(10):
        print(lanes, ":", count)

    print("\nONE-WAY INFORMATION")
    for direction, count in oneway_counts.items():
        print(direction, ":", count)

    # Check lane counts for residential roads
    residential_lanes = Counter()

    for _u, _v, _key, data in G.edges(keys=True, data=True):
        if data.get("highway") == "residential":
            lanes = str(data.get("lanes", "missing"))
            residential_lanes[lanes] += 1

    print("\nRESIDENTIAL ROAD LANE COUNTS")

    for lanes, count in residential_lanes.most_common():
        print(lanes, ":", count)


    # Summarize residential lane data
    total_residential = sum(residential_lanes.values())
    missing_residential = residential_lanes["missing"]

    print("\nRESIDENTIAL ROAD SUMMARY")
    print("Total residential edges:", total_residential)
    print("Missing lane information:", missing_residential)

    missing_percentage = (
        missing_residential / total_residential
    ) * 100

    print("Missing percentage:", round(missing_percentage, 2), "%")

    print("\nROAD CAPACITY FUNCTION TEST")

    road1 = {"highway": "residential", "lanes": "2", "oneway": False}
    road2 = {"highway": "residential", "lanes": "2", "oneway": True}
    road3 = {"highway": "residential", "oneway": False}

    print("Two-way road:", assign_capacity(road1))
    print("One-way road:", assign_capacity(road2))
    print("Missing lane data:", assign_capacity(road3))


    assign_network_capacities(G)

    # Find intersections near the study-area boundary
    center_lat = 34.0481
    center_lon = -118.5269

    boundary_candidates = []

    for node, data in G.nodes(data=True):
        lat = data["y"]
        lon = data["x"]

        # Approximate distance from center in meters
        north_south = (lat - center_lat) * 111_000
        east_west = (lon - center_lon) * 92_000

        distance = (north_south**2 + east_west**2)**0.5

        if distance >= 2500:
            boundary_candidates.append((node, round(distance)))

    print("\nPOSSIBLE BOUNDARY INTERSECTIONS")
    print("Candidates found:", len(boundary_candidates))

    for node, distance in boundary_candidates[:10]:
        print("Node:", node, "Distance:", distance, "meters")


    # Check outgoing connections for boundary candidates
    possible_exits = []

    for node, distance in boundary_candidates:
        outgoing = G.out_degree(node)

        if outgoing > 0:
            possible_exits.append((node, distance, outgoing))

    print("\nBOUNDARY NODES WITH OUTGOING ROADS")
    print("Candidates:", len(possible_exits))

    for node, distance, outgoing in possible_exits[:10]:
        print(
            "Node:", node,
            "Distance:", distance,
            "Outgoing edges:", outgoing
        )

    # Look for major roads near the study-area boundary
    major_types = {
        "primary",
        "secondary",
        "tertiary",
        "trunk",
        "motorway",
        "primary_link",
        "secondary_link",
        "tertiary_link",
        "trunk_link",
    }

    exit_road_candidates = []

    for _u, v, _key, data in G.edges(keys=True, data=True):
        road_type = data.get("highway", "")

        if isinstance(road_type, list):
            road_type = road_type[0]

        if road_type in major_types:
            if any(node == v for node, _, _ in possible_exits):
                exit_road_candidates.append({
                    "road": data.get("name", "Unnamed road"),
                    "type": road_type,
                    "node": v,
                    "capacity": data["capacity"]
                })

    print("\nPOTENTIAL MAJOR EXIT ROADS")
    print("Candidates found:", len(exit_road_candidates))

    for road in exit_road_candidates[:10]:
        print(road)

    # Use the node nearest the study-area center
    start_node = ox.distance.nearest_nodes(
        G, X=center_lon, Y=center_lat
    )

    # Find nodes reachable by driving from the center
    reachable = nx.descendants(G, start_node)
    reachable.add(start_node)

    reachable_exits = []

    for road in exit_road_candidates:
        if road["node"] in reachable:
            reachable_exits.append(road)

    print("\nREACHABLE EXIT-ROAD CANDIDATES")
    print("Candidates:", len(reachable_exits))

    for road in reachable_exits[:10]:
        print(road)

    # Find nodes with only one road connection
    dead_end_nodes = []

    for node in G.nodes:
        neighbors = set(G.predecessors(node)) | set(G.successors(node))

        if len(neighbors) == 1:
            dead_end_nodes.append(node)

    print("\nDEAD-END OR TERMINAL NODES")
    print("Number found:", len(dead_end_nodes))


    # Find terminal nodes near the study-area boundary
    boundary_terminal_nodes = []

    for node in dead_end_nodes:
        data = G.nodes[node]

        lat = data["y"]
        lon = data["x"]

        north_south = (lat - center_lat) * 111_000
        east_west = (lon - center_lon) * 92_000

        distance = (north_south**2 + east_west**2)**0.5

        if distance >= 2500:
            boundary_terminal_nodes.append((node, round(distance)))

    print("\nBOUNDARY TERMINAL NODES")
    print("Candidates found:", len(boundary_terminal_nodes))

    for node, distance in boundary_terminal_nodes[:10]:
        print("Node:", node, "Distance:", distance, "meters")


    print("\nBOUNDARY TERMINAL ROAD DETAILS")

    for node, distance in boundary_terminal_nodes:
        incoming = list(G.in_edges(node, keys=True, data=True))
        outgoing = list(G.out_edges(node, keys=True, data=True))

        if incoming:
            u, v, key, data = incoming[0]
            print(
                "Node:", node,
                "| Road:", data.get("name", "Unnamed"),
                "| Direction: incoming",
                "| Distance:", distance
            )
        elif outgoing:
            u, v, key, data = outgoing[0]
            print(
                "Node:", node,
                "| Road:", data.get("name", "Unnamed"),
                "| Direction: outgoing",
                "| Distance:", distance
            )


    # Check terminal nodes that allow outgoing traffic
    outgoing_terminals = []

    for node, _distance in boundary_terminal_nodes:
        incoming_count = G.in_degree(node)
        outgoing_count = G.out_degree(node)

        if outgoing_count > 0:
            outgoing_terminals.append(node)

        print(
            "Node:", node,
            "| Incoming:", incoming_count,
            "| Outgoing:", outgoing_count
        )

    print("\nBOUNDARY TERMINAL DIRECTION SUMMARY")
    print("Total boundary terminals:", len(boundary_terminal_nodes))
    print("Terminals with outgoing edges:", len(outgoing_terminals))

    larger_G = download_roads_with_deadline(center, distance=3500)

    # Check all shared nodes for outbound geographic boundary crossings.
    bbox = ox.utils_geo.bbox_from_point(center, dist=3000)
    confirmed_crossings = find_boundary_crossings(G, larger_G, bbox)

    print("\nBOUNDARY-CROSSING CONNECTIONS")
    print("Connections found:", len(confirmed_crossings))

    for node, neighbor in confirmed_crossings[:10]:
        print("Inside node:", node, "Outside node:", neighbor)


    # Identify road names for possible boundary crossings
    print("\nBOUNDARY CROSSING ROAD DETAILS")

    for inside_node, outside_node in confirmed_crossings:
        road_edges = larger_G.get_edge_data(inside_node, outside_node)

        if road_edges:
            for _key, data in road_edges.items():
                print(
                    "Road:", data.get("name", "Unnamed"),
                    "| Type:", data.get("highway", "Unknown"),
                    "| Inside node:", inside_node,
                    "| Outside node:", outside_node,
                    "| One-way:", data.get("oneway", False)
                )


    # Compare distances of possible boundary crossings


    print("\nOUTWARD ROAD CONNECTION CHECK")

    for inside_node, outside_node in confirmed_crossings:
        inside_distance = distance_from_center(
        inside_node, larger_G, center_lat, center_lon
    )
        outside_distance = distance_from_center(
        outside_node, larger_G, center_lat, center_lon
    )

        print(
            "Inside node:", inside_node,
            "| Inside distance:", round(inside_distance),
            "| Outside distance:", round(outside_distance),
            "| Moving outward:", outside_distance > inside_distance
        )

    # Identify intersections connected to residential roads
    residential_start_nodes = set()

    for u, v, _key, data in G.edges(keys=True, data=True):
        road_type = data.get("highway", "")

        if isinstance(road_type, list):
            is_residential = "residential" in road_type
        else:
            is_residential = road_type == "residential"

        if is_residential:
            residential_start_nodes.add(u)
            residential_start_nodes.add(v)

    print("\nRESIDENTIAL STARTING NODES")
    print("Total:", len(residential_start_nodes))

    for node in sorted(residential_start_nodes)[:10]:
        print("Starting node:", node)


    # Find the residential nodes that can reach a candidate exit
    exit_nodes = {inside for inside, outside in confirmed_crossings}

    # Reverse the graph to find nodes that can reach the exits
    reverse_G = G.reverse(copy=False)

    nodes_reaching_exits = set()

    for exit_node in exit_nodes:
        if exit_node in G:
            nodes_reaching_exits.update(
                nx.descendants(reverse_G, exit_node)
            )
            nodes_reaching_exits.add(exit_node)

    usable_start_nodes = residential_start_nodes & nodes_reaching_exits

    print("\nRESIDENTIAL ACCESS TO CANDIDATE EXITS")
    print("Residential candidates:", len(residential_start_nodes))
    print("Candidates able to reach an exit:", len(usable_start_nodes))
    print(
        "Candidates unable to reach an exit:",
        len(residential_start_nodes) - len(usable_start_nodes)
    )


    save_network(G)

if __name__ == "__main__":
    main()
