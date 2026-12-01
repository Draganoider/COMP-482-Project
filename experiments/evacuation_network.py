
from pathlib import Path

import networkx as nx
import osmnx as ox

from evac.network import FlowNetwork

ROAD_DATA = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "palisades_roads_snapshot.graphml"
)
CANDIDATE_EXITS = (14109380556,)


def build_evacuation_network(capacity_scenario="baseline"):
    """Build an evacuation network from residential origins to candidate exits."""
    graph = ox.load_graphml(ROAD_DATA)
    if capacity_scenario not in ("baseline", "road_type"):
        raise ValueError(f"Unknown capacity scenario: {capacity_scenario}")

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

        road_network.add_edge(u, v, capacity)

        road_type = data.get("highway", "")
        if isinstance(road_type, list):
            is_residential = "residential" in road_type
        else:
            is_residential = road_type == "residential"

        if is_residential:
            residential_nodes.update((u, v))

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

    network = road_network.with_super_terminals(
        sources=starting_nodes,
        sinks=exits,
    )

    return network, "s", "t"
