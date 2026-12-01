
"""Tests for the shared residential-to-exit evacuation network builder."""
import sys
from pathlib import Path

import networkx as nx
import osmnx as ox
import pytest

from evac.edmonds_karp import edmonds_karp
from evac.network import FlowNetwork

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))

import evacuation_network


def test_builder_selects_reachable_residential_nodes(monkeypatch):
    graph = nx.MultiDiGraph()

    # Two residential starting nodes can reach the exit.
    graph.add_edge(1, 2, highway="residential", capacity=100)
    graph.add_edge(2, 3, highway="primary", capacity=100)
    graph.add_edge(4, 2, highway="residential", capacity=50)

    # This residential road cannot reach the exit.
    graph.add_edge(5, 6, highway="residential", capacity=100)

    monkeypatch.setattr(
        evacuation_network.ox,
        "load_graphml",
        lambda path: graph,
    )
    monkeypatch.setattr(
        evacuation_network,
        "CANDIDATE_EXITS",
        (3,),
    )

    network, source, sink = evacuation_network.build_evacuation_network()

    assert source == "s"
    assert sink == "t"

    # Original road edges plus terminal connections.
    assert network.num_nodes == 8
    assert network.num_edges == 8

    # Only nodes 1, 2, and 4 can reach exit 3.
    source_edges = [
        edge
        for edge in network.edges()
        if network.tail(edge) == source
    ]

    assert {network.head(edge) for edge in source_edges} == {1, 2, 4}

    # Artificial connections must not count as physical roads.
    assert len(list(network.roads())) == 4

def test_builder_rejects_missing_exit(monkeypatch):
    graph = nx.MultiDiGraph()
    graph.add_edge(1, 2, highway="residential", capacity=100)

    monkeypatch.setattr(
        evacuation_network.ox,
        "load_graphml",
        lambda path: graph,
    )

    # Node 99 does not exist in the graph.
    monkeypatch.setattr(
        evacuation_network,
        "CANDIDATE_EXITS",
        (99,),
    )

    with pytest.raises(
        ValueError,
        match="No candidate evacuation exits exist",
    ):
        evacuation_network.build_evacuation_network()

def test_builder_rejects_unreachable_residential_nodes(monkeypatch):
    graph = nx.MultiDiGraph()

    # Residential nodes 1 and 2 cannot reach exit 4.
    graph.add_edge(1, 2, highway="residential", capacity=100)

    # Exit 4 exists, but is disconnected from the residential road.
    graph.add_edge(3, 4, highway="primary", capacity=100)

    monkeypatch.setattr(
        evacuation_network.ox,
        "load_graphml",
        lambda path: graph,
    )

    monkeypatch.setattr(
        evacuation_network,
        "CANDIDATE_EXITS",
        (4,),
    )

    with pytest.raises(
        ValueError,
        match="No residential starting nodes can reach",
    ):
        evacuation_network.build_evacuation_network()

def test_palisades_sample_matches_networkx():
    sample_path = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "palisades_sample.graphml"
    )
    graph = ox.load_graphml(sample_path)

    team_network = FlowNetwork()
    reference_graph = nx.DiGraph()
    reference_graph.add_nodes_from(graph.nodes)

    for node in graph.nodes:
        team_network.add_node(node)

    for u, v, _key, data in graph.edges(keys=True, data=True):
        capacity = int(data["capacity"])
        team_network.add_edge(u, v, capacity)

        if reference_graph.has_edge(u, v):
            reference_graph[u][v]["capacity"] += capacity
        else:
            reference_graph.add_edge(u, v, capacity=capacity)

    source = next(iter(reference_graph.nodes))
    reachable = nx.descendants(reference_graph, source)

    assert reachable, "Sample source must reach another node"
    sink = sorted(reachable)[-1]

    expected = nx.maximum_flow_value(
        reference_graph,
        source,
        sink,
        capacity="capacity",
    )
    actual = edmonds_karp(team_network, source, sink)

    assert actual.value == expected


def test_builder_road_type_scenario(monkeypatch):
    graph = nx.MultiDiGraph()

    graph.add_edge(
        1, 2,
        highway="residential",
        capacity=800,
    )
    graph.add_edge(
        2, 3,
        highway="secondary",
        capacity=800,
    )

    monkeypatch.setattr(
        evacuation_network.ox,
        "load_graphml",
        lambda path: graph,
    )
    monkeypatch.setattr(
        evacuation_network,
        "CANDIDATE_EXITS",
        (3,),
    )

    baseline, source, sink = (
        evacuation_network.build_evacuation_network()
    )

    scenario, _, _ = (
        evacuation_network.build_evacuation_network(
            capacity_scenario="road_type"
        )
    )

    def road_capacities(network):
        return {
            (network.tail(edge), network.head(edge)):
                network.capacity(edge)
            for edge in network.roads()
        }

    assert road_capacities(baseline)[(1, 2)] == 800
    assert road_capacities(baseline)[(2, 3)] == 800

    assert road_capacities(scenario)[(1, 2)] == 800
    assert road_capacities(scenario)[(2, 3)] == 1200

    assert edmonds_karp(baseline, source, sink).value == 800
    assert edmonds_karp(scenario, source, sink).value == 1200
