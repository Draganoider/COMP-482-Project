"""Checks on the map app's evacuation over time (issue #47): experiments/export_app_timeline.py.

Two kinds. On small hand-made networks, `timeline` must read the solved time-expanded flow back
exactly: at every step, the cars waiting (holdover flow), driving (road copy flow) and already out
add up to the max flow, the waits split between homes and intersections without loss, and the
routes of the decomposition carry every road copy's flow. On the committed files in results/app/,
the same sums must hold, so the map never shows a car twice or loses one. Rerun
`python experiments/export_app_timeline.py` if the file checks fail after a model change.
"""

import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from evac.edmonds_karp import edmonds_karp
from evac.ford_fulkerson import ford_fulkerson
from evac.time_expanded import TimedRoad, build_time_expanded, max_cars_out

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))

import export_app_timeline  # noqa: E402

RESULTS = ROOT / "results" / "app"
STEP = 60  # one-minute steps: 60k cars per hour is k cars per step


def small_instance(closing=None):
    """Two homes feeding one narrow road to a shelter, so cars must queue; a slow bypass; a loop
    road (a node joined to itself) that a holdover must not be mistaken for; and, optionally, the
    narrow road closing at step `closing`."""
    roads = [
        TimedRoad("a", "m", 60 * 4, 1),
        TimedRoad("b", "m", 60 * 4, 1),
        TimedRoad("m", "x", 60 * 2, 1, closing),  # the bottleneck: 2 cars per step
        TimedRoad("m", "y", 60 * 1, 3),  # a slow bypass to a second shelter
        TimedRoad("m", "m", 60 * 3, 1),  # a loop road
        TimedRoad("a", "b", 60 * 5, 2),
    ]
    return roads, ["a", "b"], ["x", "y"], {"a": 6, "b": 5}


def holdover_flow(expanded, result):
    """Flow on each holdover edge, per (node, step), read from the network directly."""
    out = Counter()
    network = expanded.network
    for e in network.edges():
        u, v = network.tail(e), network.head(e)
        if (
            e not in expanded.road_copy_of
            and isinstance(u, tuple)
            and isinstance(v, tuple)
            and u[0] == v[0]
            and isinstance(u[1], int)
            and v[1] == u[1] + 1
        ):
            out[(u[0], u[1])] += result.flow[e]
    return +out


@pytest.mark.parametrize("solver", [ford_fulkerson, edmonds_karp])
@pytest.mark.parametrize("closing", [None, 3])
@pytest.mark.parametrize("horizon", [2, 4, 7])
def test_timeline_reads_the_flow_back_exactly(solver, closing, horizon):
    roads, homes, shelters, supply = small_instance(closing)
    expanded = build_time_expanded(roads, homes, shelters, horizon, STEP, supply)
    result = max_cars_out(expanded, solver)
    data = export_app_timeline.timeline(expanded, result, roads)
    value = result.value
    assert data["value"] == value and data["supply"] == sum(supply.values())

    # Each road copy is traced to its road: same ends, departure plus travel time.
    for e, (i, k) in expanded.road_copy_of.items():
        road = roads[i]
        tail, head = expanded.network.tail(e), expanded.network.head(e)
        assert tail == (road.tail, k) and head == (road.head, k + road.travel_steps)

    held = holdover_flow(expanded, result)
    for k, step in enumerate(data["steps"]):
        waiting = Counter(dict(map(tuple, step["at_home"]))) + Counter(
            dict(map(tuple, step["queued"]))
        )
        assert waiting == Counter({v: f for (v, j), f in held.items() if j == k})
        # Waiting, driving and out add up to the max flow at every step.
        assert sum(waiting.values()) + step["driving"] + step["out"] == value
        assert step["driving"] == sum(c for _, c in step["on_road"])
        assert step["at_home_total"] == sum(c for _, c in step["at_home"]) + data["supply"] - value
        blocked, queued = dict(map(tuple, step["blocked"])), dict(map(tuple, step["queued"]))
        assert all(blocked[v] <= queued[v] for v in blocked)
        for i, cars in step["entering"]:
            assert cars <= data["road_capacity_per_step"][i]
    assert data["steps"][-1]["out"] == value

    # The routes carry the max flow and every road copy's flow, and drive forward in time.
    assert sum(r["cars"] for r in data["routes"]) == value
    entering = Counter()
    for route in data["routes"]:
        assert route["home"] in homes and route["exit"] in shelters
        previous = 0
        for i, depart, arrive in route["legs"]:
            assert previous <= depart < arrive <= horizon
            entering[(i, depart)] += route["cars"]
            previous = arrive
        assert previous <= route["out_step"]
    for k, step in enumerate(data["steps"]):
        assert dict(map(tuple, step["entering"])) == {
            i: c for (i, j), c in entering.items() if j == k
        }

    # The minimum cut has the max flow's capacity (max-flow min-cut theorem).
    cut = sum(
        data["road_capacity_per_step"][i] for step in data["steps"] for i in step["cut"]
    ) + sum(supply[h] for h in data["cut_homes"])
    assert data["cut_capacity"] == cut == value


def test_cars_queue_behind_a_full_road():
    # 11 cars, a 2-per-step road to x and a 1-per-step bypass: some cars must wait at m.
    roads, homes, shelters, supply = small_instance()
    expanded = build_time_expanded(roads, homes, shelters, 6, STEP, supply)
    data = export_app_timeline.timeline(expanded, max_cars_out(expanded), roads)
    assert any(step["held_blocked"] > 0 for step in data["steps"])


# --- The committed export -----------------------------------------------------------------------


def committed():
    index = RESULTS / export_app_timeline.INDEX
    if not index.exists():
        return []
    return [e["file"] for e in json.loads(index.read_text(encoding="utf-8"))["timelines"]]


@pytest.fixture(scope="module", params=committed() or [None])
def exported(request):
    if request.param is None:
        pytest.skip("results/app/timelines.json has not been generated")
    return json.loads((RESULTS / request.param).read_text(encoding="utf-8"))


def test_every_scenario_and_solver_is_exported():
    files = committed()
    if not files:
        pytest.skip("results/app/timelines.json has not been generated")
    expected = {
        export_app_timeline.scenario_file(s, v).name
        for s in export_app_timeline.SCENARIOS
        for v in export_app_timeline.SOLVERS
    }
    assert set(files) == expected
    for name in files:
        assert (RESULTS / name).stat().st_size < 2 * 1024 * 1024  # AGENTS.md hard rule 7


def test_each_step_adds_up_to_the_max_flow(exported):
    meta = exported["meta"]
    for step in exported["steps"]:
        held = sum(c for _, c in step["queued"])
        at_home = sum(c for _, c in step["at_home"])
        driving = sum(c for _, c in step["on_road"])
        assert (held, driving) == (step["held"], step["driving"])
        assert held + at_home + driving + step["out"] == meta["cars_out"]
        assert step["at_home_total"] + held + driving + step["out"] == meta["cars_at_homes"]
    assert exported["steps"][-1]["out"] == meta["cars_out"]


def test_routes_add_up_to_the_max_flow_and_every_road_copy(exported):
    meta = exported["meta"]
    step_s = meta["step_seconds"]
    assert sum(r["cars"] for r in exported["routes"]) == meta["cars_out"] == meta["cut_capacity"]
    assert len(exported["routes"]) == meta["routes"]
    entering, on_road = defaultdict(Counter), defaultdict(Counter)
    for route in exported["routes"]:
        for road, depart, arrive in route["legs"]:
            entering[depart][road] += route["cars"]
            for k in range(depart, arrive):
                on_road[k][road] += route["cars"]
    capacity = exported["roads"]["capacity_per_step"]
    for step in exported["steps"]:
        k = step["step"]
        assert dict(map(tuple, step["entering"])) == dict(entering[k])
        assert dict(map(tuple, step["on_road"])) == dict(on_road[k])
        assert all(cars <= capacity[str(road)] for road, cars in step["entering"])
        assert step["full_roads"] >= len(step["cut"])  # every cut road copy is full
    sent = {h: s for h, _, s in exported["homes"]}
    assert sum(sent.values()) == meta["cars_out"]
    assert step_s == 45 and meta["horizon_min"] == 24  # D16


def test_no_car_drives_onto_a_closed_road(exported):
    fire = exported["fire"]
    if fire is None:
        assert exported["meta"]["scenario"] == "none"
        return
    last = {road: step for road, _, step in fire["road_closing"]}
    for route in exported["routes"]:
        for road, _depart, arrive in route["legs"]:
            assert road not in last or arrive <= last[road]


def test_both_solvers_agree_on_the_cars_out_and_the_cut():
    by_scenario = defaultdict(list)
    for name in committed():
        data = json.loads((RESULTS / name).read_text(encoding="utf-8"))
        cut = [sorted(step["cut"]) for step in data["steps"]]
        by_scenario[data["meta"]["scenario"]].append(
            (data["meta"]["cars_out"], cut, data["cut_homes"])
        )
    if not by_scenario:
        pytest.skip("results/app/timelines.json has not been generated")
    for results in by_scenario.values():
        assert all(r == results[0] for r in results)


# --- Loops drawn as waits (issue #49, plan D19) -------------------------------------------------


def test_a_loop_becomes_waiting_where_it_starts():
    # h -> a -> h -> b -> x: the car drives a -> h and back; it should wait at h for two steps.
    nodes = ["s", ("h", "supply"), ("h", 0), ("a", 1), ("h", 2), ("b", 3), ("x", 4), "t"]
    edges = [10, 11, 12, 13, 14, 15, 16]
    holdovers = {("h", 0): 100, ("h", 1): 101, ("b", 3): 102}
    new_nodes, new_edges, replaced = export_app_timeline.wait_instead_of_loops(
        nodes, edges, holdovers
    )
    assert replaced == 1
    assert new_nodes == [
        "s",
        ("h", "supply"),
        ("h", 0),
        ("h", 1),
        ("h", 2),
        ("b", 3),
        ("x", 4),
        "t",
    ]
    assert new_edges == [10, 11, 100, 101, 14, 15, 16]


def test_a_loop_stays_if_the_intersection_closes_meanwhile():
    nodes = ["s", ("h", "supply"), ("h", 0), ("a", 1), ("h", 2), ("x", 3), "t"]
    edges = [10, 11, 12, 13, 14, 15]
    holdovers = {("h", 0): 100}  # no (h, 1) -> (h, 2): the fire closed h at step 1
    assert export_app_timeline.wait_instead_of_loops(nodes, edges, holdovers) == (
        nodes,
        edges,
        0,
    )


def looping_instance():
    """A home next to a slow exit road and a block it can drive round: a max flow may send cars
    round the block (h -> a -> h) instead of holding them at h."""
    roads = [
        TimedRoad("h", "x", 60 * 2, 1),  # 2 cars per step to the shelter
        TimedRoad("h", "a", 60 * 5, 1),
        TimedRoad("a", "h", 60 * 5, 1),
    ]
    return roads, ["h"], ["x"], {"h": 9}


@pytest.mark.parametrize("solver", [ford_fulkerson, edmonds_karp])
@pytest.mark.parametrize("instance", [small_instance, looping_instance])
@pytest.mark.parametrize("horizon", [3, 5, 8])
def test_unlooped_routes_are_still_a_max_flow(solver, instance, horizon):
    roads, homes, shelters, supply = instance()
    expanded = build_time_expanded(roads, homes, shelters, horizon, STEP, supply)
    result = max_cars_out(expanded, solver)
    raw = export_app_timeline.timeline(expanded, result, roads)
    data = export_app_timeline.timeline(expanded, result, roads, unloop=True)
    value = result.value
    # Same cars out by every step, the same minimum cut, and every count adds up.
    assert [s["out"] for s in data["steps"]] == [s["out"] for s in raw["steps"]]
    assert [s["cut"] for s in data["steps"]] == [s["cut"] for s in raw["steps"]]
    assert data["cut_capacity"] == value == sum(r["cars"] for r in data["routes"])
    for step in data["steps"]:
        waiting = sum(c for _, c in step["at_home"]) + sum(c for _, c in step["queued"])
        assert waiting + step["driving"] + step["out"] == value
        for i, cars in step["entering"]:
            assert cars <= data["road_capacity_per_step"][i]
        # Every cut road copy is still full: a cut edge is saturated by every max flow.
        entering = dict(map(tuple, step["entering"]))
        for i in step["cut"]:
            assert entering[i] == data["road_capacity_per_step"][i]
    # Routes chain road to road forward in time, and never come back to an intersection.
    for route in data["routes"]:
        at, previous = route["home"], 0
        visited = [at]
        for i, depart, arrive in route["legs"]:
            assert roads[i].tail == at and previous <= depart < arrive <= horizon
            at, previous = roads[i].head, arrive
            visited.append(at)
        assert at == route["exit"] and len(set(visited)) == len(visited)
    assert data["loops_replaced"] >= 0 and raw["loops_replaced"] == 0


def test_a_looping_max_flow_is_drawn_waiting():
    # Edmonds-Karp sends cars round the block here; drawn unlooped, they wait at h instead.
    roads, homes, shelters, supply = looping_instance()
    expanded = build_time_expanded(roads, homes, shelters, 6, STEP, supply)
    result = max_cars_out(expanded, edmonds_karp)
    raw = export_app_timeline.timeline(expanded, result, roads)
    data = export_app_timeline.timeline(expanded, result, roads, unloop=True)
    raw_roads = sum(len(r["legs"]) * r["cars"] for r in raw["routes"])
    new_roads = sum(len(r["legs"]) * r["cars"] for r in data["routes"])
    assert raw_roads > new_roads and data["loops_replaced"] == 4  # the raw flow drives loops
    assert all(len(r["legs"]) == 1 for r in data["routes"])  # straight down h -> x


# --- What the committed export says, step by step (issue #49) -----------------------------------


def network_roads():
    path = RESULTS / "network.json"
    if not path.exists():
        pytest.skip("results/app/network.json has not been generated")
    return {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))["roads"]}


def test_committed_routes_wait_instead_of_driving_loops(exported):
    roads = network_roads()
    for route in exported["routes"]:
        visited = [route["home"]]
        for road, _depart, _arrive in route["legs"]:
            assert roads[road]["from"] == visited[-1]
            visited.append(roads[road]["to"])
        assert visited[-1] == route["exit"]
        assert len(set(visited)) == len(visited), "a route still drives a loop"


def test_exits_and_jams_add_up(exported):
    previous = 0
    for step in exported["steps"]:
        arrived = sum(c for _, c in step["exits"])
        assert step["out"] - previous == arrived  # cars reaching an exit at this step
        previous = step["out"]
        by_node = Counter()
        for node, _road, cars in step["waiting_for"]:
            by_node[node] += cars
        assert dict(by_node) == dict(map(tuple, step["blocked"]))
    shelters = dict(map(tuple, exported["shelters"]))
    total = Counter()
    for step in exported["steps"]:
        total.update(dict(map(tuple, step["exits"])))
    assert {x: c for x, c in shelters.items() if c} == dict(total)


def test_the_story_names_real_jams_and_events(exported):
    roads = network_roads()
    steps, story, meta = exported["steps"], exported["story"], exported["meta"]
    assert len(story) == len(steps)
    assert story[0]["kind"] == "start" and story[-1]["kind"] == "end"
    assert f"{meta['cars_out']:,} of {meta['cars_at_homes']:,} cars are out" in story[-1]["text"]
    closing_steps = set()
    if exported["fire"]:
        step_s = meta["step_seconds"]
        closing_steps = {
            min(len(steps) - 1, math.ceil(minutes * 60 / step_s - 1e-9))
            for _road, minutes, _last in exported["fire"]["road_closing"]
        }
    first_out = next(k for k, s in enumerate(steps) if s["out"])
    for k, line in enumerate(story):
        assert line["text"] and line["kind"] in {"start", "out", "fire", "jam", "flow", "end"}
        if line["kind"] == "jam":
            # The biggest jam at this step, at the junction and road the data names.
            biggest = max(cars for _, _, cars in steps[k]["waiting_for"])
            assert line["cars"] == biggest >= export_app_timeline.JAM_MIN_CARS
            assert [line["node"], line["road"], line["cars"]] in steps[k]["waiting_for"]
            assert line["at"] == exported["nodes"][str(line["node"])]
            name = roads[line["road"]]["name"]
            assert not name or name in line["text"]
            assert f"{line['cars']:,} cars" in line["text"]
        elif line["kind"] == "fire":
            assert exported["fire"] is not None
            recent = range(k - export_app_timeline.EVENT_STEPS + 1, k + 1)
            assert any(j in closing_steps for j in recent)
        elif line["kind"] == "out":
            assert first_out <= k < first_out + export_app_timeline.EVENT_STEPS
            assert f"{steps[first_out]['out']:,} cars are out" in line["text"]
        elif line["kind"] == "flow":
            assert f"{steps[k]['out']:,} out so far" in line["text"]
