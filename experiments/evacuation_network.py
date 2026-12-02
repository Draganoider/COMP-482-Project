
from pathlib import Path

import networkx as nx
import osmnx as ox

from evac.network import FlowNetwork

try:
    from experiments.road_capacity import estimate_signalized_capacity
except ModuleNotFoundError as exc:
    if exc.name != "experiments":
        raise
    from road_capacity import estimate_signalized_capacity

ROAD_DATA = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "palisades_roads_snapshot.graphml"
)
# Outbound boundary nodes identified using the larger road network.
CANDIDATE_EXITS = (
    122569528,
    122569559,
    122610494,
    122614797,
    122685798,
    122685848,
    122685849,
    122767028,
    122767050,
    122773778,
    122773809,
    122785644,
    122790227,
    122790243,
    122790246,
    122857915,
    122919066,
    122919070,
    122919077,
    122925012,
    122990191,
    123082461,
    123138338,
    123224920,
    123257603,
    123257609,
    536314583,
    6031886275,
    9416815557,
    10076396238,
    12489336559,
    13593901464,
    14109380556,
)

def find_signalized_nodes(graph):
    """Return nodes identified as traffic signals in OSM data."""
    return {
        node
        for node, data in graph.nodes(data=True)
        if data.get("highway") == "traffic_signals"
    }

def intersection_node(node, signal_nodes, side):
    """Map a signalized intersection to its entry or exit node."""
    if node not in signal_nodes:
        return node

    if side not in ("in", "out"):
        raise ValueError(f"Unknown intersection side: {side}")

    return (node, side)

def add_scenario_road(network, u, v, capacity, signal_nodes):
    """Connect a directed road using split signalized intersections."""
    start = intersection_node(u, signal_nodes, "out")
    end = intersection_node(v, signal_nodes, "in")

    return network.add_edge(start, end, capacity)

def add_signal_constraints(network, signal_capacities):
    """Add assumed capacity limits for signalized intersections."""
    constraint_edges = []

    for node, capacity in signal_capacities.items():
        if capacity < 0:
            raise ValueError("Signal capacity cannot be negative")

        entry = (node, "in")
        exit_node = (node, "out")

        edge = network.add_edge(entry, exit_node, capacity)
        constraint_edges.append(edge)

    return constraint_edges

def build_evacuation_network(capacity_scenario="baseline"):
    """Build an evacuation network from residential origins to candidate exits."""
    graph = ox.load_graphml(ROAD_DATA)
    if capacity_scenario not in (
        "baseline",
        "road_type",
        "hcm_informed",
    ):
        raise ValueError(f"Unknown capacity scenario: {capacity_scenario}")

    signal_nodes = (
        find_signalized_nodes(graph)
        if capacity_scenario == "hcm_informed"
        else set()
    )

    road_network = FlowNetwork()

    for node in graph.nodes:
        road_network.add_node(node)

    residential_nodes = set()

    for u, v, _key, data in graph.edges(keys=True, data=True):
        capacity = int(data["capacity"])

        if capacity_scenario == "road_type":
        # Illustrative sensitivity assumptions, not HCM-calibrated values.
            factors = {
                "residential": 1.0,
                "unclassified": 1.0,
                "tertiary": 1.25,
                "tertiary_link": 1.25,
                "secondary": 1.5,
                "secondary_link": 1.5,
                "primary": 1.75,
                "trunk": 2.0,
                "trunk_link": 2.0,
         }

            road_type = data.get("highway", "unclassified")
            if isinstance(road_type, list):
                road_type = road_type[0]

            capacity = round(capacity * factors.get(road_type, 1.0))

        add_scenario_road(
            road_network,
            u,
            v,
            capacity,
            signal_nodes,
        )

        road_type = data.get("highway", "")
        if isinstance(road_type, list):
            is_residential = "residential" in road_type
        else:
            is_residential = road_type == "residential"

        if is_residential:
            residential_nodes.update((u, v))

    if capacity_scenario == "hcm_informed":
        signal_capacities = {
            node: estimate_signalized_capacity(
            lanes_per_direction=1,
            saturation_flow_per_lane=1900,
            green_ratio=0.5,
        )
    for node in signal_nodes
}

        add_signal_constraints(
            road_network,
            signal_capacities,
        )

    exits = [node for node in CANDIDATE_EXITS if node in graph]

    if not exits:
        raise ValueError("No candidate evacuation exits exist in the road network")

    reachable_nodes = set()
    reversed_graph = graph.reverse(copy=False)

    for exit_node in exits:
        reachable_nodes.update(nx.descendants(reversed_graph, exit_node))
        reachable_nodes.add(exit_node)

    starting_nodes = sorted((residential_nodes & reachable_nodes) - set(exits))

    if not starting_nodes:
        raise ValueError("No residential starting nodes can reach a candidate exit")

    if capacity_scenario == "hcm_informed":
        starting_nodes = [
            intersection_node(node, signal_nodes, "in")
            for node in starting_nodes
        ]

    if capacity_scenario == "hcm_informed":
        exits = [
            intersection_node(node, signal_nodes, "out")
            for node in exits
        ]

    network = road_network.with_super_terminals(
        sources=starting_nodes,
        sinks=exits,
    )

    return network, "s", "t"
