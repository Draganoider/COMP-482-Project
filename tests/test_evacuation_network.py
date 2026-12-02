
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

def test_intersection_node_mapping():
    signals = {123, 456}

    # Signalized nodes receive separate entry and exit identifiers.
    assert evacuation_network.intersection_node(
        123, signals, "in"
    ) == (123, "in")

    assert evacuation_network.intersection_node(
        123, signals, "out"
    ) == (123, "out")

    # Ordinary intersections keep their original identifiers.
    assert evacuation_network.intersection_node(
        789, signals, "in"
    ) == 789

    assert evacuation_network.intersection_node(
        789, signals, "out"
    ) == 789

    # Invalid sides are rejected for signalized nodes.
    with pytest.raises(ValueError, match="Unknown intersection side"):
        evacuation_network.intersection_node(
            123, signals, "invalid"
        )

def test_hcm_signalized_intersection_limits_flow(monkeypatch):
    graph = nx.MultiDiGraph()

    graph.add_node(2, highway="traffic_signals")

    graph.add_edge(1, 2, highway="residential", capacity=100)
    graph.add_edge(4, 2, highway="residential", capacity=100)
    graph.add_edge(2, 3, highway="primary", capacity=300)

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
        evacuation_network.build_evacuation_network("baseline")
    )

    assert edmonds_karp(baseline, source, sink).value == 300


def test_hcm_scenario_limits_signalized_intersection(monkeypatch):
    graph = nx.MultiDiGraph()

    graph.add_node(2, highway="traffic_signals")

    graph.add_edge(1, 2, highway="residential", capacity=1000)
    graph.add_edge(4, 2, highway="residential", capacity=1000)
    graph.add_edge(2, 3, highway="primary", capacity=3000)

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
        evacuation_network.build_evacuation_network("baseline")
    )

    assert edmonds_karp(baseline, source, sink).value == 3000

    hcm_network, source, sink = (
        evacuation_network.build_evacuation_network("hcm_informed")
    )

    assert edmonds_karp(hcm_network, source, sink).value == 950

def test_add_scenario_road():
    network = FlowNetwork()
    signals = {200}

    # Road entering a signalized intersection.
    incoming = evacuation_network.add_scenario_road(
        network, 100, 200, 500, signals
    )

    # Road leaving a signalized intersection.
    outgoing = evacuation_network.add_scenario_road(
        network, 200, 300, 600, signals
    )

    assert network.tail(incoming) == 100
    assert network.head(incoming) == (200, "in")
    assert network.capacity(incoming) == 500

    assert network.tail(outgoing) == (200, "out")
    assert network.head(outgoing) == 300
    assert network.capacity(outgoing) == 600

def test_add_signal_constraints():
    network = FlowNetwork()

    edges = evacuation_network.add_signal_constraints(
        network,
        {
            200: 950,
            300: 1900,
        },
    )

    assert len(edges) == 2

    assert network.tail(edges[0]) == (200, "in")
    assert network.head(edges[0]) == (200, "out")
    assert network.capacity(edges[0]) == 950

    assert network.tail(edges[1]) == (300, "in")
    assert network.head(edges[1]) == (300, "out")
    assert network.capacity(edges[1]) == 1900

    with pytest.raises(ValueError, match="Signal capacity"):
        evacuation_network.add_signal_constraints(
            network,
            {400: -1},
        )


def test_builder_multiple_exits(monkeypatch):
    graph = nx.MultiDiGraph()

    graph.add_edge(1, 2, highway="residential", capacity=800)
    graph.add_edge(2, 3, highway="primary", capacity=800)
    graph.add_edge(2, 4, highway="primary", capacity=1600)

    monkeypatch.setattr(
        evacuation_network.ox,
        "load_graphml",
        lambda path: graph,
    )
    monkeypatch.setattr(
        evacuation_network,
        "CANDIDATE_EXITS",
        (3, 4),
    )

    network, source, sink = (
        evacuation_network.build_evacuation_network()
    )

    sink_edges = [
        edge
        for edge in network.edges()
        if network.head(edge) == sink
    ]

    assert {network.tail(edge) for edge in sink_edges} == {3, 4}
    assert edmonds_karp(network, source, sink).value == 2400


def test_hcm_signalized_exit(monkeypatch):
    graph = nx.MultiDiGraph()

    graph.add_node(3, highway="traffic_signals")
    graph.add_edge(1, 2, highway="residential", capacity=2000)
    graph.add_edge(2, 3, highway="primary", capacity=2000)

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

    network, source, sink = (
        evacuation_network.build_evacuation_network("hcm_informed")
    )

    sink_edges = [
        edge
        for edge in network.edges()
        if network.head(edge) == sink
    ]

    assert {network.tail(edge) for edge in sink_edges} == {(3, "out")}
    assert edmonds_karp(network, source, sink).value == 950


def test_palisades_multiple_exit_model():
    graph = ox.load_graphml(evacuation_network.ROAD_DATA)
    exits = evacuation_network.CANDIDATE_EXITS

    assert len(exits) == 33
    assert len(set(exits)) == 33
    assert all(node in graph for node in exits)
    assert all(graph.in_degree(node) > 0 for node in exits)

    network, source, sink = (
        evacuation_network.build_evacuation_network()
    )

    assert edmonds_karp(network, source, sink).value == 45600
