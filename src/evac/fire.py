"""Fire arrival times over a grid of map cells, by Dijkstra's algorithm with a binary heap.

Implements layer 2's fire model (proposal section 7, plan *Scope*) and the pseudocode in
analysis/fire-spread.md section 3: FireArrival (Dijkstra, Kleinberg and Tardos section 4.4, with
the priority queue a binary heap, section 2.5) and RoadClosing.

The model. The area is a grid of square cells, `cell_size` metres on a side. The fire spreads from
a cell to each of its eight neighbours (king moves). Wind blows towards the compass bearing
`wind.toward_deg` with a dimensionless strength `wind.strength` w, 0 <= w < 1. A step from cell a
to a neighbour b, whose centres are d metres apart in direction theta (the angle between the step
and the wind), takes

    spread_time(a, b) = d / (base_rate * (1 + w * cos(theta)))     minutes,

with `base_rate` the spread rate in still air, in metres per minute. Downwind the fire is 1 + w
times as fast as in still air, upwind 1 - w times; since w < 1 every spread time is positive, which
is what Dijkstra's algorithm needs. The rate is our own simplification (a cosine in the wind angle),
not a calibrated fire-behaviour model: no fuel, slope or moisture, and a constant wind
(analysis/fire-spread.md, Limitations).

Roads. A road is a polyline of points in metres. Its cells are the cells of points sampled along
it at most half a cell apart, both ends included. Its closing time is the earliest arrival time
over its cells; a road none of whose cells the fire reaches never closes (`None`).

The heap counts its own work (inserts, extract-mins, decrease-keys) for the analysis's
O(N log N) bound (AGENTS.md, Writing algorithm code).
"""

import math
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass

Cell = tuple[int, int]  # (row, column); row 0 is the southern edge, column 0 the western edge
Point = tuple[float, float]  # (x, y) in metres: x east, y north

# The eight king-move neighbours, as (row step, column step).
NEIGHBOUR_STEPS = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))


@dataclass(frozen=True)
class Grid:
    """A `rows` x `cols` grid of square cells `cell_size` metres wide, whose south-west corner is
    at (`x0`, `y0`) metres. Cell (r, c) covers x in [x0 + c * size, x0 + (c + 1) * size) and y in
    [y0 + r * size, y0 + (r + 1) * size)."""

    rows: int
    cols: int
    cell_size: float
    x0: float = 0.0
    y0: float = 0.0

    def __post_init__(self) -> None:
        if self.rows < 1 or self.cols < 1:
            raise ValueError("a grid needs at least one row and one column")
        if not self.cell_size > 0:
            raise ValueError("cell_size must be positive")

    @classmethod
    def covering(cls, points: Iterable[Point], cell_size: float) -> "Grid":
        """The smallest grid of `cell_size` cells, anchored at the points' south-west corner, that
        contains every point."""
        xs, ys = zip(*points, strict=True)
        x0, y0 = min(xs), min(ys)
        cols = int((max(xs) - x0) // cell_size) + 1
        rows = int((max(ys) - y0) // cell_size) + 1
        return cls(rows, cols, cell_size, x0, y0)

    @property
    def num_cells(self) -> int:
        return self.rows * self.cols

    def __contains__(self, cell: Cell) -> bool:
        r, c = cell
        return 0 <= r < self.rows and 0 <= c < self.cols

    def cell_of(self, point: Point) -> Cell | None:
        """The cell containing `point`, or None if it lies outside the grid."""
        x, y = point
        c = math.floor((x - self.x0) / self.cell_size)
        r = math.floor((y - self.y0) / self.cell_size)
        return (r, c) if (r, c) in self else None

    def center(self, cell: Cell) -> Point:
        r, c = cell
        return (self.x0 + (c + 0.5) * self.cell_size, self.y0 + (r + 0.5) * self.cell_size)

    def neighbours(self, cell: Cell) -> Iterable[Cell]:
        """The up to eight king-move neighbours of `cell` inside the grid."""
        r, c = cell
        for dr, dc in NEIGHBOUR_STEPS:
            if 0 <= r + dr < self.rows and 0 <= c + dc < self.cols:
                yield (r + dr, c + dc)


@dataclass(frozen=True)
class Wind:
    """A constant wind blowing towards compass bearing `toward_deg` (0 north, 90 east), with
    strength 0 <= `strength` < 1: the fire spreads 1 + strength times as fast downwind as in still
    air, and 1 - strength times as fast upwind."""

    strength: float = 0.0
    toward_deg: float = 0.0

    def __post_init__(self) -> None:
        if not 0 <= self.strength < 1:
            raise ValueError(f"wind strength must be in [0, 1), got {self.strength}")


CALM = Wind()


def spread_time(grid: Grid, a: Cell, b: Cell, wind: Wind, base_rate: float) -> float:
    """Minutes for the fire to spread from cell `a` to neighbouring cell `b`:
    d / (base_rate * (1 + w cos theta)), with d the distance between the cells' centres in metres
    and theta the angle between the step a -> b and the direction the wind blows towards."""
    if not base_rate > 0:
        raise ValueError("base_rate must be positive")
    dx = (b[1] - a[1]) * grid.cell_size  # east
    dy = (b[0] - a[0]) * grid.cell_size  # north
    d = math.hypot(dx, dy)
    bearing = math.radians(wind.toward_deg)
    wx, wy = math.sin(bearing), math.cos(bearing)  # unit vector the wind blows towards
    cos_theta = (dx * wx + dy * wy) / d
    return d / (base_rate * (1 + wind.strength * cos_theta))


class BinaryHeap:
    """A min-priority queue of distinct items, as an array-based binary heap with a position map
    so that `decrease_key` can find an item (Kleinberg and Tardos section 2.5).

    Each operation is O(log n) for n items in the heap. `inserts`, `extract_mins` and
    `decrease_keys` count the operations, and `swaps` the element moves inside them, for the
    analysis.
    """

    def __init__(self) -> None:
        self._keys: list[float] = []
        self._items: list[Hashable] = []
        self._pos: dict[Hashable, int] = {}
        self.inserts = self.extract_mins = self.decrease_keys = self.swaps = 0

    def __len__(self) -> int:
        return len(self._items)

    def __contains__(self, item: Hashable) -> bool:
        return item in self._pos

    def key(self, item: Hashable) -> float:
        return self._keys[self._pos[item]]

    def insert(self, item: Hashable, key: float) -> None:
        if item in self._pos:
            raise ValueError(f"{item!r} is already in the heap")
        self.inserts += 1
        self._keys.append(key)
        self._items.append(item)
        self._pos[item] = len(self._items) - 1
        self._sift_up(len(self._items) - 1)

    def extract_min(self) -> tuple[Hashable, float]:
        if not self._items:
            raise IndexError("extract_min from an empty heap")
        self.extract_mins += 1
        item, key = self._items[0], self._keys[0]
        last = len(self._items) - 1
        if last > 0:
            self._swap(0, last)
        self._items.pop()
        self._keys.pop()
        del self._pos[item]
        if self._items:
            self._sift_down(0)
        return item, key

    def decrease_key(self, item: Hashable, key: float) -> None:
        i = self._pos[item]
        if key > self._keys[i]:
            raise ValueError("decrease_key can't raise a key")
        self.decrease_keys += 1
        self._keys[i] = key
        self._sift_up(i)

    def _swap(self, i: int, j: int) -> None:
        self.swaps += 1
        items, keys = self._items, self._keys
        items[i], items[j] = items[j], items[i]
        keys[i], keys[j] = keys[j], keys[i]
        self._pos[items[i]] = i
        self._pos[items[j]] = j

    def _sift_up(self, i: int) -> None:
        while i > 0:
            parent = (i - 1) // 2
            if self._keys[i] >= self._keys[parent]:
                return
            self._swap(i, parent)
            i = parent

    def _sift_down(self, i: int) -> None:
        n = len(self._items)
        while True:
            smallest, left, right = i, 2 * i + 1, 2 * i + 2
            if left < n and self._keys[left] < self._keys[smallest]:
                smallest = left
            if right < n and self._keys[right] < self._keys[smallest]:
                smallest = right
            if smallest == i:
                return
            self._swap(i, smallest)
            i = smallest


@dataclass
class FireResult:
    """What FireArrival returns: the arrival time in minutes of every cell the fire reaches (cells
    it never reaches are absent), and the heap's operation counts."""

    arrival: dict[Cell, float]
    inserts: int
    extract_mins: int
    decrease_keys: int
    swaps: int
    relaxations: int  # edges (a, b) examined on line 8 of FireArrival

    @property
    def heap_operations(self) -> int:
        return self.inserts + self.extract_mins + self.decrease_keys

    def time(self, cell: Cell) -> float:
        """The cell's arrival time, or infinity if the fire never reaches it."""
        return self.arrival.get(cell, math.inf)


def fire_arrival_times(
    grid: Grid,
    ignitions: Iterable[Cell],
    wind: Wind = CALM,
    base_rate: float = 1.0,
    blocked: Iterable[Cell] = (),
) -> FireResult:
    """FireArrival: the earliest time the fire reaches each cell, starting at time 0 in every cell
    of `ignitions`, by Dijkstra's algorithm with a binary heap.

    `blocked` cells don't burn and the fire can't pass through them (water, a firebreak).
    Runs in O(N log N) for N cells, since each cell has at most eight neighbours.
    """
    blocked = set(blocked)
    heap = BinaryHeap()
    arrival: dict[Cell, float] = {}  # final arrival times: the set S of finished cells
    for cell in ignitions:
        if cell not in grid:
            raise ValueError(f"ignition {cell} is outside the grid")
        if cell not in blocked and cell not in heap:
            heap.insert(cell, 0.0)
    relaxations = 0
    while heap:
        u, t_u = heap.extract_min()
        arrival[u] = t_u
        for v in grid.neighbours(u):
            if v in blocked or v in arrival:
                continue
            relaxations += 1
            t_v = t_u + spread_time(grid, u, v, wind, base_rate)
            if v not in heap:
                heap.insert(v, t_v)
            elif t_v < heap.key(v):
                heap.decrease_key(v, t_v)
    return FireResult(
        arrival=arrival,
        inserts=heap.inserts,
        extract_mins=heap.extract_mins,
        decrease_keys=heap.decrease_keys,
        swaps=heap.swaps,
        relaxations=relaxations,
    )


def road_cells(grid: Grid, polyline: Sequence[Point]) -> set[Cell]:
    """The cells a road passes through: the cells of points sampled along each segment of
    `polyline` at most half a cell apart, both ends included. Points outside the grid are
    skipped. Sampling at half a cell can miss a cell the road only clips at a corner; it never
    adds a cell the road doesn't touch."""
    if not polyline:
        raise ValueError("a road needs at least one point")
    cells: set[Cell] = set()
    step = grid.cell_size / 2
    points = list(polyline)
    for (x1, y1), (x2, y2) in zip(points, points[1:], strict=False):
        pieces = max(1, math.ceil(math.hypot(x2 - x1, y2 - y1) / step))
        for k in range(pieces):
            f = k / pieces
            cell = grid.cell_of((x1 + f * (x2 - x1), y1 + f * (y2 - y1)))
            if cell is not None:
                cells.add(cell)
    last = grid.cell_of(points[-1])
    if last is not None:
        cells.add(last)
    return cells


def road_closing_times(
    grid: Grid, fire: FireResult, roads: Mapping[Hashable, Sequence[Point]]
) -> dict[Hashable, float | None]:
    """RoadClosing: each road's closing time in minutes, the earliest fire arrival over its cells
    (`road_cells`), or None if the fire reaches none of them, so the road never closes."""
    closing: dict[Hashable, float | None] = {}
    for road, polyline in roads.items():
        t = min((fire.time(cell) for cell in road_cells(grid, polyline)), default=math.inf)
        closing[road] = None if math.isinf(t) else t
    return closing
