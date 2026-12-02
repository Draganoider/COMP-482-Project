"""Checks on the map app's evacuation over time (issue #47): experiments/export_app_timeline.py.

Two kinds. On small hand-made networks, `timeline` must read the solved time-expanded flow back
exactly: at every step, the cars waiting (holdover flow), driving (road copy flow) and already out
add up to the max flow, the waits split between homes and intersections without loss, and the
routes of the decomposition carry every road copy's flow. On the committed files in results/app/,
the same sums must hold, so the map never shows a car twice or loses one. Rerun
`python experiments/export_app_timeline.py` if the file checks fail after a model change.
"""

import json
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
