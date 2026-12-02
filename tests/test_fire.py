"""Tests for the fire model in src/evac/fire.py (issue #31).

The reference is Bellman-Ford in its simplest form: relax every directed cell-to-neighbour edge
until nothing changes. It is obviously correct for positive edge times and shares nothing with
Dijkstra but `spread_time`, the model itself.
"""

import math
import random

import pytest

from evac.fire import (
    CALM,
    BinaryHeap,
    Grid,
    Wind,
    fire_arrival_times,
    road_cells,
    road_closing_times,
    spread_time,
)


def bellman_ford_arrival(grid, ignitions, wind, base_rate, blocked=()):
    """Arrival times by relaxing every edge until nothing changes (the brute-force reference)."""
    blocked = set(blocked)
    cells = [(r, c) for r in range(grid.rows) for c in range(grid.cols) if (r, c) not in blocked]
    dist = {cell: math.inf for cell in cells}
    for cell in ignitions:
        if cell not in blocked:
            dist[cell] = 0.0
    changed = True
    while changed:
        changed = False
        for u in cells:
            if math.isinf(dist[u]):
                continue
            for v in grid.neighbours(u):
                if v in blocked:
                    continue
                t = dist[u] + spread_time(grid, u, v, wind, base_rate)
                if t < dist[v]:
                    dist[v] = t
                    changed = True
    return {cell: t for cell, t in dist.items() if not math.isinf(t)}


def random_case(seed):
    rng = random.Random(seed)
    grid = Grid(rng.randint(1, 9), rng.randint(1, 9), rng.choice([10.0, 30.0, 100.0]))
    cells = [(r, c) for r in range(grid.rows) for c in range(grid.cols)]
    ignitions = rng.sample(cells, rng.randint(1, min(3, len(cells))))
    blocked = {cell for cell in cells if rng.random() < 0.2} - set(ignitions[:1])
    wind = Wind(rng.choice([0.0, rng.random() * 0.95]), rng.uniform(0, 360))
    return grid, ignitions, wind, rng.uniform(0.5, 50), blocked


@pytest.mark.parametrize("seed", range(300))
def test_matches_bellman_ford_on_random_grids_and_winds(seed):
    grid, ignitions, wind, rate, blocked = random_case(seed)
    fire = fire_arrival_times(grid, ignitions, wind, rate, blocked)
    expected = bellman_ford_arrival(grid, ignitions, wind, rate, blocked)
    assert fire.arrival.keys() == expected.keys()
    for cell, t in expected.items():
        assert fire.arrival[cell] == pytest.approx(t, rel=1e-12, abs=1e-12)


def test_calm_arrival_grows_evenly_with_grid_distance():
    # One row of cells 10 m wide, fire spreading at 2 m/min: 5 minutes per cell.
    fire = fire_arrival_times(Grid(1, 6, 10.0), [(0, 0)], CALM, base_rate=2.0)
    assert [fire.arrival[(0, c)] for c in range(6)] == pytest.approx([0, 5, 10, 15, 20, 25])


def test_calm_arrival_is_octile_distance_over_rate():
    # With no wind, the fastest king-move path to (r, c) from (0, 0) takes max(r, c) - min(r, c)
    # straight steps and min(r, c) diagonal ones.
    size, rate = 30.0, 3.0
    fire = fire_arrival_times(Grid(7, 9, size), [(0, 0)], CALM, rate)
    for (r, c), t in fire.arrival.items():
        lo, hi = sorted((r, c))
        assert t == pytest.approx(size * ((hi - lo) + math.sqrt(2) * lo) / rate)


def test_calm_fire_is_symmetric_around_the_ignition():
    fire = fire_arrival_times(Grid(9, 9, 10.0), [(4, 4)], CALM, 1.0)
    for (r, c), t in fire.arrival.items():
        assert fire.arrival[(8 - r, c)] == pytest.approx(t)
        assert fire.arrival[(c, r)] == pytest.approx(t)


def test_wind_speeds_the_fire_downwind_and_slows_it_upwind():
    grid = Grid(1, 3, 10.0)
    east = Wind(0.5, 90.0)  # blowing towards the east, the direction of increasing column
    fire = fire_arrival_times(grid, [(0, 1)], east, base_rate=1.0)
    assert fire.arrival[(0, 2)] == pytest.approx(10 / 1.5)  # downwind: 1 + w
    assert fire.arrival[(0, 0)] == pytest.approx(10 / 0.5)  # upwind: 1 - w
    # A wind across the step doesn't change it.
    assert spread_time(grid, (0, 1), (0, 2), Wind(0.9, 0.0), 1.0) == pytest.approx(10.0)


def test_wind_strength_must_be_below_one():
    with pytest.raises(ValueError):
        Wind(1.0, 0.0)
    with pytest.raises(ValueError):
        Wind(-0.1, 0.0)


def test_blocked_cells_stop_the_fire():
    grid = Grid(3, 3, 1.0)
    wall = {(0, 1), (1, 1), (2, 1)}
    fire = fire_arrival_times(grid, [(1, 0)], CALM, 1.0, blocked=wall)
    assert set(fire.arrival) == {(0, 0), (1, 0), (2, 0)}
    assert math.isinf(fire.time((1, 2)))


def test_every_cell_is_inserted_and_extracted_once():
    grid = Grid(6, 7, 10.0)
    fire = fire_arrival_times(grid, [(2, 3)], Wind(0.6, 45.0), 1.0)
    assert fire.inserts == fire.extract_mins == grid.num_cells
    assert fire.relaxations <= 8 * grid.num_cells
    assert fire.heap_operations == fire.inserts + fire.extract_mins + fire.decrease_keys


def test_heap_operations_stay_within_n_log_n():
    # At most N inserts, N extract-mins and 8N decrease-keys, each at most log2 N swaps.
    for size in (4, 16, 64):
        grid = Grid(size, size, 10.0)
        fire = fire_arrival_times(grid, [(0, 0)], Wind(0.7, 200.0), 1.0)
        n = grid.num_cells
        assert fire.heap_operations <= 10 * n
        assert fire.swaps <= 10 * n * max(1, math.log2(n))


def test_binary_heap_sorts_and_decreases_keys():
    rng = random.Random(7)
    heap = BinaryHeap()
    keys = {i: rng.random() for i in range(200)}
    for item, key in keys.items():
        heap.insert(item, key)
    for item in range(0, 200, 3):
        keys[item] /= 2
        heap.decrease_key(item, keys[item])
    out = [heap.extract_min() for _ in range(len(heap))]
    assert [key for _, key in out] == sorted(keys.values())
    assert {item for item, _ in out} == set(keys)
    with pytest.raises(IndexError):
        heap.extract_min()


def test_binary_heap_rejects_a_raised_key_and_a_duplicate():
    heap = BinaryHeap()
    heap.insert("a", 1.0)
    with pytest.raises(ValueError):
        heap.decrease_key("a", 2.0)
    with pytest.raises(ValueError):
        heap.insert("a", 0.5)


def test_grid_covering_and_cell_of():
    grid = Grid.covering([(0.0, 0.0), (95.0, 41.0)], 10.0)
    assert (grid.rows, grid.cols) == (5, 10)
    assert grid.cell_of((95.0, 41.0)) == (4, 9)
    assert grid.cell_of((-1.0, 0.0)) is None
    assert grid.center((0, 0)) == (5.0, 5.0)


def test_road_cells_follow_the_polyline():
    grid = Grid(5, 5, 10.0)
    # Along row 0 from x = 5 to x = 45, then north to y = 25.
    assert road_cells(grid, [(5.0, 5.0), (45.0, 5.0), (45.0, 25.0)]) == {
        (0, 0), (0, 1), (0, 2), (0, 3), (0, 4), (1, 4), (2, 4),
    }
    assert road_cells(grid, [(15.0, 15.0)]) == {(1, 1)}


def test_every_road_gets_the_earliest_arrival_over_its_cells():
    grid = Grid(1, 10, 10.0)
    fire = fire_arrival_times(grid, [(0, 0)], CALM, 1.0)
    roads = {"near": [(5.0, 5.0), (25.0, 5.0)], "far": [(95.0, 5.0), (65.0, 5.0)]}
    closing = road_closing_times(grid, fire, roads)
    assert closing == {"near": pytest.approx(0.0), "far": pytest.approx(60.0)}


def test_a_road_the_fire_never_reaches_never_closes():
    grid = Grid(3, 5, 10.0)
    wall = {(0, 2), (1, 2), (2, 2)}
    fire = fire_arrival_times(grid, [(1, 0)], CALM, 1.0, blocked=wall)
    roads = {"west": [(5.0, 5.0), (15.0, 25.0)], "east": [(35.0, 5.0), (45.0, 25.0)],
             "outside": [(500.0, 500.0), (600.0, 500.0)]}
    closing = road_closing_times(grid, fire, roads)
    assert closing["west"] is not None
    assert closing["east"] is None
    assert closing["outside"] is None
    assert set(closing) == set(roads)
