"""The time-expanded network: the most cars that reach a shelter within a horizon, as max flow.

Implements layer 2's second half (proposal section 7, plan *Scope*) and the pseudocode in
analysis/time-expanded.md section 3: BuildTimeExpanded, then our own max flow (Edmonds-Karp, the
faster of the two on our inputs in E1) on the result. The construction is Ford and Fulkerson's
time-expanded network (Flows in Networks, 1962, chapter III), the model Borgwardt et al. (2024)
use for wildfire evacuation.

Time runs in whole steps of `step_seconds`, from 0 to the horizon K. Node (v, k) is intersection v
at step k. For each road e = (u, v) with capacity c_e cars per hour and a travel time of
sigma_e >= 1 steps, and each departure step k with k + sigma_e <= K, there is a road copy
(u, k) -> (v, k + sigma_e) with capacity floor(c_e * step_seconds / 3600), the cars the road can
take in one step. A road that closes at step z (the fire reaches it) keeps only the copies that
arrive by then, k + sigma_e <= z. Holdover edges (v, k) -> (v, k + 1), unlimited, let cars wait;
an intersection the fire reaches at step z keeps only those with k + 1 <= z. A super-source s
joins every home at step 0 (all cars are at home when the order is given), with the home's supply
of cars or unlimited, and every shelter at every step joins a super-sink t. A car that reaches a
shelter is out.

Optional pruning (on by default) drops the nodes (v, k) no car can be at, or that can't reach a
shelter by K even with no fire: k is less than v's earliest step from any home, or k plus v's
shortest time to a shelter is more than K. No s-t path uses them, so the max flow is unchanged
(analysis/time-expanded.md section 4); the tests check it.
"""

import math
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from evac.edmonds_karp import edmonds_karp
from evac.fire import BinaryHeap
from evac.network import FlowNetwork, Node
from evac.results import MaxFlowResult

SECONDS_PER_HOUR = 3600


@dataclass(frozen=True)
class TimedRoad:
    """One direction of one road: `capacity` cars per hour, `travel_steps` >= 1 whole steps to
    drive it, and `closes_at`, the last step at which a car may still arrive on it (None: never
    closes)."""

    tail: Node
    head: Node
    capacity: int
    travel_steps: int
    closes_at: int | None = None

    def __post_init__(self) -> None:
        if self.capacity < 0:
            raise ValueError("capacity must be at least 0")
        if self.travel_steps < 1:
            raise ValueError("travel_steps must be at least 1")


def travel_steps(length_m: float, speed_mps: float, step_seconds: int) -> int:
    """A road's travel time in whole steps: its length over its speed, rounded up, and at least
    one step. Rounding up means no car is faster than the speed limit in the model."""
    if length_m < 0 or speed_mps <= 0 or step_seconds <= 0:
        raise ValueError("length must be >= 0, speed and step > 0")
    return max(1, math.ceil(length_m / speed_mps / step_seconds - 1e-9))


def closing_step(closing_minutes: float | None, step_seconds: int) -> int | None:
    """The last step at which a car may arrive on a road the fire reaches at `closing_minutes`:
    floor(closing time / step). None (never closes) stays None."""
    if closing_minutes is None:
        return None
    return math.floor(closing_minutes * 60 / step_seconds + 1e-9)


def per_step_capacity(capacity_per_hour: int, step_seconds: int) -> int:
    """The whole number of cars a road of `capacity_per_hour` takes in one step, rounded down so
    a step never carries more than the hourly rate allows."""
    return capacity_per_hour * step_seconds // SECONDS_PER_HOUR


@dataclass
class TimeExpanded:
    """A time-expanded network ready for max flow, from `s` to `t`, and its size."""

    network: FlowNetwork
    s: Node
    t: Node
    horizon: int  # K, in steps
    step_seconds: int
    road_copies: int
    holdover_edges: int
    terminal_edges: int
    # Each road copy's edge id -> (the road's index in the `roads` given to build_time_expanded,
    # its departure step). Lets a flow on the expanded network be read back per road and step
    # (the map app's timeline, experiments/export_app_timeline.py).
    road_copy_of: dict[int, tuple[int, int]] = field(default_factory=dict)

    @property
    def num_nodes(self) -> int:
        return self.network.num_nodes

    @property
    def num_edges(self) -> int:
        return self.network.num_edges


def _earliest_steps(
    starts: Iterable[Node], roads: Sequence[TimedRoad], forward: bool
) -> dict[Node, int]:
    """Shortest travel time in steps from any of `starts` (forward) or to any of them (backward)
    over all roads, ignoring capacities and closures. Dijkstra with the binary heap of fire.py."""
    adj: dict[Node, list[tuple[Node, int]]] = {}
    for r in roads:
        u, v = (r.tail, r.head) if forward else (r.head, r.tail)
        adj.setdefault(u, []).append((v, r.travel_steps))
    dist: dict[Node, int] = {}
    heap = BinaryHeap()
    for v in starts:
        if v not in heap:
            heap.insert(v, 0)
    while heap:
        u, d = heap.extract_min()
        dist[u] = d
        for v, w in adj.get(u, ()):
            if v in dist:
                continue
            if v not in heap:
                heap.insert(v, d + w)
            elif d + w < heap.key(v):
                heap.decrease_key(v, d + w)
    return dist


def build_time_expanded(
    roads: Sequence[TimedRoad],
    homes: Iterable[Node],
    shelters: Iterable[Node],
    horizon: int,
    step_seconds: int,
    supply: Mapping[Node, int] | None = None,
    node_closes_at: Mapping[Node, int] | None = None,
    prune: bool = True,
    s: Hashable = "s",
    t: Hashable = "t",
) -> TimeExpanded:
    """BuildTimeExpanded: the time-expanded network over steps 0..`horizon`.

    `supply` gives each home's number of cars; without it every home has unlimited cars, and the
    answer is limited by the roads alone. `node_closes_at` gives the last step at which a car may
    wait at an intersection (the fire's arrival there); intersections not in it never close.
    """
    homes = list(dict.fromkeys(homes))
    shelters = list(dict.fromkeys(shelters))
    if horizon < 0:
        raise ValueError("horizon must be at least 0")
    if step_seconds <= 0:
        raise ValueError("step_seconds must be positive")
    if set(homes) & set(shelters):
        raise ValueError("a node can't be both a home and a shelter")
    node_closes_at = node_closes_at or {}
    nodes = list(dict.fromkeys([*homes, *shelters, *(n for r in roads for n in (r.tail, r.head))]))

    if prune:
        earliest = _earliest_steps(homes, roads, forward=True)
        to_shelter = _earliest_steps(shelters, roads, forward=False)

        def alive(v: Node, k: int) -> bool:
            return v in earliest and v in to_shelter and earliest[v] <= k <= horizon - to_shelter[v]
    else:

        def alive(v: Node, k: int) -> bool:
            return True

    network = FlowNetwork()
    for v in nodes:
        for k in range(horizon + 1):
            if alive(v, k):
                network.add_node((v, k))

    road_copies = 0
    road_copy_of: dict[int, tuple[int, int]] = {}
    for i, r in enumerate(roads):
        cap = per_step_capacity(r.capacity, step_seconds)
        last_arrival = horizon if r.closes_at is None else min(horizon, r.closes_at)
        for k in range(0, last_arrival - r.travel_steps + 1):
            a, b = (r.tail, k), (r.head, k + r.travel_steps)
            if a in network and b in network:
                road_copy_of[network.add_edge(a, b, cap)] = (i, k)
                road_copies += 1

    # Holdover edges can carry every car there is: more than all road copies together.
    unlimited = network.total_capacity() + 1
    holdovers = 0
    for v in nodes:
        last = min(horizon, node_closes_at.get(v, horizon))
        for k in range(last):
            if (v, k) in network and (v, k + 1) in network:
                network.add_edge((v, k), (v, k + 1), unlimited)
                holdovers += 1

    if supply is None:
        sources = [(h, 0) for h in homes if (h, 0) in network]
    else:
        sources = []
        for h in homes:
            if supply.get(h, 0) > 0 and (h, 0) in network:
                network.add_edge((h, "supply"), (h, 0), supply[h])
                sources.append((h, "supply"))
    sinks = [(x, k) for x in shelters for k in range(horizon + 1) if (x, k) in network]

    expanded = network.with_super_terminals(sources, sinks, s, t)
    return TimeExpanded(
        network=expanded,
        s=s,
        t=t,
        horizon=horizon,
        step_seconds=step_seconds,
        road_copies=road_copies,
        holdover_edges=holdovers,
        terminal_edges=len(sources) + len(sinks),
        road_copy_of=road_copy_of,
    )


def max_cars_out(expanded: TimeExpanded, solver=edmonds_karp) -> MaxFlowResult:
    """The most cars that reach a shelter by the horizon: the max flow of the time-expanded
    network, by our own `solver` (Edmonds-Karp by default)."""
    return solver(expanded.network, expanded.s, expanded.t)


def homes_that_can_get_out(expanded: TimeExpanded) -> set[Node]:
    """The homes from which some route reaches a shelter by the horizon, before the fire closes
    it, ignoring how many cars the roads can take: a BFS backwards from t over the edges of
    positive capacity. A bound on the cars out when every home has a supply."""
    network = expanded.network
    seen = {expanded.t}
    frontier = [expanded.t]
    while frontier:
        v = frontier.pop()
        for r in network.out_edges(v):
            # r is the reverse of a road e = (u, v) into v; head(r) is u.
            if network.is_reverse(r) and network.capacity(r ^ 1) > 0:
                u = network.head(r)
                if u not in seen:
                    seen.add(u)
                    frontier.append(u)
    homes = set()
    for e in network.edges():
        if network.tail(e) == expanded.s and network.head(e) in seen:
            homes.add(network.head(e)[0])  # (h, 0) or (h, "supply")
    return homes


def cars_out_by_step(expanded: TimeExpanded, result: MaxFlowResult) -> list[int]:
    """How many cars of the max flow have reached a shelter by each step 0..K, from the flow on
    the shelter-to-t edges. The last entry is the flow's value."""
    arrivals = [0] * (expanded.horizon + 1)
    network = expanded.network
    for e in network.edges():
        if network.head(e) == expanded.t:
            _, k = network.tail(e)
            arrivals[k] += result.flow[e]
    total, out = 0, []
    for a in arrivals:
        total += a
        out.append(total)
    return out
