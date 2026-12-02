"""Tests for the time-expanded network in src/evac/time_expanded.py (issue #32).

NetworkX is the reference max flow on the same expanded network (tests only, AGENTS.md hard
rule 3). H4's no-fire bound is checked against layer 1's max flow computed by our own algorithms.
"""

import random

import networkx as nx
import pytest
from conftest import to_networkx

from evac.edmonds_karp import edmonds_karp
from evac.ford_fulkerson import ford_fulkerson
from evac.network import FlowNetwork
from evac.time_expanded import (
    TimedRoad,
    build_time_expanded,
    cars_out_by_step,
    closing_step,
    homes_that_can_get_out,
    max_cars_out,
    per_step_capacity,
    travel_steps,
)

STEP = 60  # one-minute steps, so a capacity of 60k cars per hour is k cars per step


def random_instance(seed, closures=False):
    """A small random road network with travel times, homes and shelters, and, if `closures`,
    random closing steps on some roads and intersections."""
    rng = random.Random(seed)
    n = rng.randint(2, 8)
    roads = []
    for _ in range(rng.randint(1, 3 * n)):
        u, v = rng.sample(range(n), 2)
        closes = rng.choice([None, rng.randint(0, 8)]) if closures else None
        roads.append(TimedRoad(u, v, 60 * rng.randint(0, 5), rng.randint(1, 3), closes))
    nodes = list(range(n))
    rng.shuffle(nodes)
    cut = rng.randint(1, n - 1)
    homes, shelters = nodes[:cut], nodes[cut:]
    node_closes = {v: rng.randint(0, 8) for v in nodes if closures and rng.random() < 0.3}
    supply = {h: rng.randint(0, 6) for h in homes} if rng.random() < 0.5 else None
    return roads, homes, shelters, rng.randint(0, 8), supply, node_closes


def layer1_rate(roads, homes, shelters):
    """Layer 1's max flow in cars per hour on the same roads, by our own Edmonds-Karp."""
    network = FlowNetwork()
    for r in roads:
        network.add_edge(r.tail, r.head, r.capacity)
    for v in [*homes, *shelters]:
        network.add_node(v)
    return edmonds_karp(network.with_super_terminals(homes, shelters), "s", "t").value


@pytest.mark.parametrize("seed", range(200))
def test_matches_networkx_on_the_same_expanded_network(seed):
    roads, homes, shelters, horizon, supply, node_closes = random_instance(seed, closures=True)
    expanded = build_time_expanded(roads, homes, shelters, horizon, STEP, supply, node_closes)
    expected = nx.maximum_flow_value(to_networkx(expanded.network), "s", "t")
    assert max_cars_out(expanded).value == expected
    assert max_cars_out(expanded, ford_fulkerson).value == expected


@pytest.mark.parametrize("seed", range(200))
def test_pruning_never_changes_the_answer(seed):
    roads, homes, shelters, horizon, supply, node_closes = random_instance(seed, closures=True)
    pruned = build_time_expanded(roads, homes, shelters, horizon, STEP, supply, node_closes)
    full = build_time_expanded(
        roads, homes, shelters, horizon, STEP, supply, node_closes, prune=False
    )
    assert pruned.num_nodes <= full.num_nodes
    assert max_cars_out(pruned).value == max_cars_out(full).value


def test_hand_checked_one_road_travel_time_2_horizon_5():
    # One road home -> shelter, 2 cars per step, 2 steps long, horizon 5. Cars leave at steps
    # 0, 1, 2, 3 and arrive at 2, 3, 4, 5: 4 departures of 2 cars, and the first arrive at step 2.
    roads = [TimedRoad("h", "x", 120, 2)]
    expanded = build_time_expanded(roads, ["h"], ["x"], horizon=5, step_seconds=STEP)
    result = max_cars_out(expanded)
    assert result.value == 8
    assert cars_out_by_step(expanded, result) == [0, 0, 2, 4, 6, 8]
    assert expanded.road_copies == 4


def test_hand_checked_holdover_lets_cars_wait():
    # Road h -> x, 1 car per step, 1 step long, horizon 3. Cars wait at home and leave at steps
    # 0, 1 and 2: 3 cars. If the fire reaches h at step 0, nobody can wait there: 1 car.
    roads = [TimedRoad("h", "x", 60, 1)]
    assert max_cars_out(build_time_expanded(roads, ["h"], ["x"], 3, STEP)).value == 3
    burnt = build_time_expanded(roads, ["h"], ["x"], 3, STEP, node_closes_at={"h": 0})
    assert max_cars_out(burnt).value == 1
    assert burnt.holdover_edges < build_time_expanded(roads, ["h"], ["x"], 3, STEP).holdover_edges


def test_supply_limits_the_cars():
    roads = [TimedRoad("h", "x", 600, 1)]  # 10 cars per step
    expanded = build_time_expanded(roads, ["h"], ["x"], 10, STEP, supply={"h": 25})
    assert max_cars_out(expanded).value == 25
    out = cars_out_by_step(expanded, max_cars_out(expanded))
    assert out[-1] == 25


def test_a_closed_road_carries_nothing_after_it_closes():
    roads = [TimedRoad("h", "x", 120, 2, closes_at=3)]  # arrivals only at steps 2 and 3
    expanded = build_time_expanded(roads, ["h"], ["x"], 5, STEP)
    assert max_cars_out(expanded).value == 4
    roads = [TimedRoad("h", "x", 120, 2, closes_at=1)]  # closes before any car can arrive
    assert max_cars_out(build_time_expanded(roads, ["h"], ["x"], 5, STEP)).value == 0


@pytest.mark.parametrize("seed", range(200))
def test_no_fire_never_beats_layer1_rate_times_horizon(seed):
    # H4's bound: with no fire, cars out by T <= (cars per hour) x T hours, and <= the supply.
    roads, homes, shelters, horizon, supply, _ = random_instance(seed)
    expanded = build_time_expanded(roads, homes, shelters, horizon, STEP, supply)
    cars = max_cars_out(expanded).value
    rate = layer1_rate(roads, homes, shelters)
    assert cars * 3600 <= rate * horizon * STEP
    if supply is not None:
        assert cars <= sum(supply.values())


@pytest.mark.parametrize("seed", range(200))
def test_closing_roads_never_raises_the_cars_out(seed):
    roads, homes, shelters, horizon, supply, node_closes = random_instance(seed, closures=True)
    open_roads = [TimedRoad(r.tail, r.head, r.capacity, r.travel_steps) for r in roads]
    with_fire = build_time_expanded(roads, homes, shelters, horizon, STEP, supply, node_closes)
    no_fire = build_time_expanded(open_roads, homes, shelters, horizon, STEP, supply)
    assert max_cars_out(with_fire).value <= max_cars_out(no_fire).value


@pytest.mark.parametrize("seed", range(50))
def test_cars_out_grows_with_the_horizon(seed):
    roads, homes, shelters, _, supply, _ = random_instance(seed)
    values = [
        max_cars_out(build_time_expanded(roads, homes, shelters, k, STEP, supply)).value
        for k in range(8)
    ]
    assert values == sorted(values)


def test_cars_out_by_step_adds_up_to_the_flow():
    roads, homes, shelters, horizon, supply, _ = random_instance(3)
    expanded = build_time_expanded(roads, homes, shelters, horizon + 3, STEP, supply)
    result = max_cars_out(expanded)
    out = cars_out_by_step(expanded, result)
    assert out == sorted(out)
    assert out[-1] == result.value


def test_size_is_about_layers_times_nodes_and_roads():
    roads = [TimedRoad(i, i + 1, 600, 1) for i in range(5)]
    full = build_time_expanded(roads, [0], [5], 10, STEP, prune=False)
    # 6 intersections x 11 steps, plus s and t; road copies 5 x 10; holdovers 6 x 10.
    assert full.num_nodes == 6 * 11 + 2
    assert full.road_copies == 5 * 10
    assert full.holdover_edges == 6 * 10
    assert full.terminal_edges == 1 + 11
    assert full.num_edges == full.road_copies + full.holdover_edges + full.terminal_edges


def test_unit_conversions():
    assert per_step_capacity(800, 45) == 10
    assert per_step_capacity(800, 60) == 13  # rounded down: 13.3 cars
    assert travel_steps(150.0, 10.0, 45) == 1  # 15 s rounds up to one step
    assert travel_steps(450.0, 10.0, 45) == 1  # exactly one step
    assert travel_steps(451.0, 10.0, 45) == 2
    assert travel_steps(0.0, 10.0, 45) == 1  # never zero steps
    assert closing_step(None, 45) is None
    assert closing_step(3.0, 45) == 4  # 180 s / 45 s
    assert closing_step(2.9, 45) == 3


def test_rejects_bad_input():
    with pytest.raises(ValueError):
        TimedRoad("a", "b", 10, 0)
    with pytest.raises(ValueError):
        build_time_expanded([TimedRoad("a", "b", 60, 1)], ["a"], ["a"], 3, STEP)
    with pytest.raises(ValueError):
        build_time_expanded([TimedRoad("a", "b", 60, 1)], ["a"], ["b"], -1, STEP)


def test_homes_that_can_get_out():
    # a -> x is open; b -> x closes before any car can arrive; c has no road at all.
    roads = [TimedRoad("a", "x", 60, 1), TimedRoad("b", "x", 60, 2, closes_at=1)]
    expanded = build_time_expanded(roads, ["a", "b", "c"], ["x"], 4, STEP, prune=False)
    assert homes_that_can_get_out(expanded) == {"a"}
    with_supply = build_time_expanded(
        roads, ["a", "b", "c"], ["x"], 4, STEP, supply={"a": 2, "b": 2, "c": 2}
    )
    assert homes_that_can_get_out(with_supply) == {"a"}
    open_roads = [TimedRoad("a", "x", 60, 1), TimedRoad("b", "x", 60, 2)]
    expanded = build_time_expanded(open_roads, ["a", "b", "c"], ["x"], 4, STEP)
    assert homes_that_can_get_out(expanded) == {"a", "b"}
