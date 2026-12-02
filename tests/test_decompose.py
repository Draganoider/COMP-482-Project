"""Tests for the flow decomposition in src/evac/decompose.py (issue #36).

On many small random networks, and on the max flows both of our algorithms find there, the paths
and cycles must add back up to the flow on every road, the paths alone to the max flow, and every
path must run from s to t along roads that carry flow.
"""

from collections import Counter

import pytest
from conftest import small_random_network

from evac.decompose import decompose_flow
from evac.edmonds_karp import edmonds_karp
from evac.ford_fulkerson import ford_fulkerson
from evac.generators import random_network
from evac.network import FlowNetwork


def check_decomposition(network, s, t, flow, value):
    """Every property the decomposition promises, for a flow `flow` of value `value`."""
    result = decompose_flow(network, s, t, flow)

    used = Counter()
    for item in result.paths + result.cycles:
        assert item.amount >= 1
        assert len(item.nodes) == len(item.edges) + 1
        for i, e in enumerate(item.edges):
            assert not network.is_reverse(e)
            assert flow[e] > 0, "a path or cycle uses a road with no flow"
            assert network.tail(e) == item.nodes[i]
            assert network.head(e) == item.nodes[i + 1]
            used[e] += item.amount

    for path in result.paths:
        assert path.nodes[0] == s and path.nodes[-1] == t
        assert len(set(path.nodes)) == len(path.nodes), "a path repeats a node"
    for cycle in result.cycles:
        assert cycle.nodes[0] == cycle.nodes[-1]
        assert len(set(cycle.nodes[:-1])) == len(cycle.nodes) - 1, "a cycle repeats a node"

    assert all(used[e] == f for e, f in flow.items()), "paths and cycles don't sum to the flow"
    assert result.value == value
    positive = sum(1 for f in flow.values() if f > 0)
    assert len(result.paths) + len(result.cycles) <= positive  # each one empties a road
    return result


@pytest.mark.parametrize("algorithm", [edmonds_karp, ford_fulkerson])
def test_random_networks_decompose_back_to_the_max_flow(random_networks, algorithm):
    for network in random_networks:
        t = network.num_nodes - 1
        max_flow = algorithm(network, 0, t)
        check_decomposition(network, 0, t, max_flow.flow, max_flow.value)


def test_larger_random_networks():
    for seed in range(20):
        network = random_network(200, 800, 50, seed)
        max_flow = edmonds_karp(network, 0, 199)
        check_decomposition(network, 0, 199, max_flow.flow, max_flow.value)


def test_uses_the_networks_current_flow_by_default():
    network = small_random_network(7)
    t = network.num_nodes - 1
    max_flow = edmonds_karp(network, 0, t)
    assert decompose_flow(network, 0, t).paths == decompose_flow(network, 0, t, max_flow.flow).paths


def test_cycles_are_removed_and_reported():
    # s -> a -> t carries 3; a -> b -> c -> a is a circulation of 2 that adds nothing to the value.
    network = FlowNetwork()
    sa = network.add_edge("s", "a", 5)
    at = network.add_edge("a", "t", 5)
    ab = network.add_edge("a", "b", 5)
    bc = network.add_edge("b", "c", 5)
    ca = network.add_edge("c", "a", 5)
    flow = {sa: 3, at: 3, ab: 2, bc: 2, ca: 2}

    result = check_decomposition(network, "s", "t", flow, 3)

    assert [(p.nodes, p.amount) for p in result.paths] == [(["s", "a", "t"], 3)]
    assert len(result.cycles) == 1
    assert sorted(result.cycles[0].edges) == sorted([ab, bc, ca])
    assert result.cycles[0].amount == 2


def test_a_cycle_met_on_the_way_to_t():
    # The walk from s goes s -> a -> b -> a before it reaches t, so it must cut the cycle off and
    # carry on from a.
    network = FlowNetwork()
    sa = network.add_edge("s", "a", 9)
    ab = network.add_edge("a", "b", 9)
    ba = network.add_edge("b", "a", 9)
    at = network.add_edge("a", "t", 9)
    flow = {sa: 4, ab: 1, ba: 1, at: 4}

    result = check_decomposition(network, "s", "t", flow, 4)

    assert [(p.nodes, p.amount) for p in result.paths] == [(["s", "a", "t"], 4)]
    assert [(c.nodes, c.amount) for c in result.cycles] == [(["a", "b", "a"], 1)]


def test_a_circulation_far_from_s():
    network = FlowNetwork()
    network.add_edge("s", "t", 1)
    xy = network.add_edge("x", "y", 3)
    yx = network.add_edge("y", "x", 3)

    result = check_decomposition(network, "s", "t", {xy: 2, yx: 2}, 0)

    assert result.paths == []
    assert [c.amount for c in result.cycles] == [2]


def test_parallel_roads_are_separate_paths():
    network = FlowNetwork()
    first = network.add_edge("s", "t", 2)
    second = network.add_edge("s", "t", 5)
    result = check_decomposition(network, "s", "t", {first: 2, second: 5}, 7)
    assert sorted(p.amount for p in result.paths) == [2, 5]


def test_zero_flow_has_no_paths():
    network = small_random_network(3)
    result = decompose_flow(network, 0, network.num_nodes - 1, {})
    assert result.paths == [] and result.cycles == [] and result.value == 0


def test_super_terminal_network():
    roads = FlowNetwork()
    roads.add_edge("home1", "mid", 4)
    roads.add_edge("home2", "mid", 3)
    roads.add_edge("mid", "exit1", 5)
    roads.add_edge("home2", "exit2", 2)
    network = roads.with_super_terminals(["home1", "home2"], ["exit1", "exit2"])
    max_flow = edmonds_karp(network, "s", "t")
    result = check_decomposition(network, "s", "t", max_flow.flow, max_flow.value)
    assert result.value == 7
    for path in result.paths:
        assert network.is_terminal_edge(path.edges[0]) and network.is_terminal_edge(path.edges[-1])


@pytest.mark.parametrize(
    "flow, message",
    [
        ({0: 6}, "outside"),  # over capacity
        ({0: -1}, "outside"),
        ({0: 2}, "not conserved"),  # s -> a carries 2, a -> t carries 0
        ({0: 1, 2: 1, 4: 1}, "into the source"),  # flow also comes back into s
        ({1: 1}, "aren't roads"),  # a reverse edge id
    ],
)
def test_rejects_what_isnt_a_flow(flow, message):
    network = FlowNetwork()
    network.add_edge("s", "a", 5)  # id 0
    network.add_edge("a", "t", 5)  # id 2
    network.add_edge("t", "s", 5)  # id 4
    with pytest.raises(ValueError, match=message):
        decompose_flow(network, "s", "t", flow)


def test_rejects_bad_terminals():
    network = FlowNetwork()
    network.add_edge("s", "t", 1)
    with pytest.raises(ValueError):
        decompose_flow(network, "s", "s")
    with pytest.raises(KeyError):
        decompose_flow(network, "s", "nowhere")
