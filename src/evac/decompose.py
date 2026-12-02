"""Flow decomposition: split a flow into s-t paths and cycles, each carrying a whole amount.

Implements the decomposition in analysis/max-flow.md section 5 (Kleinberg and Tardos section 7.1,
where it underlies the fact that a flow's value is carried by s-t paths; Cormen et al. state it as
the flow decomposition lemma). It is how layer 3 turns the max flow into car routes: each path is
a route from a home to an exit, and its amount is the cars per hour that take it.

Pseudocode (section 5): repeatedly walk from s along roads that still carry flow. If the walk
reaches t, it is a path: take the smallest flow on it, record the path with that amount and
subtract it. If the walk comes back to a node it has already visited, the part since that visit is
a cycle with flow on it: record it, subtract its smallest flow and walk on from where it started.
When s has no flow left, every flow that is left goes round cycles, which are removed the same way.

Each subtraction empties at least one road, so there are at most E paths and cycles together, and
each walk is at most V steps long between subtractions, so the whole decomposition is O(V * E).
The roads leaving each node are scanned with a pointer that only moves forward, because a road
whose flow reaches 0 never gets flow back; `steps` counts walk steps for the runtime claim.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from evac.network import FlowNetwork, Node


@dataclass(frozen=True)
class FlowPath:
    """A path or cycle and the flow it carries.

    ``edges`` are road ids (even), in order; ``nodes`` are the nodes they pass, so
    ``len(nodes) == len(edges) + 1``. A path runs from s to t; a cycle starts and ends at the same
    node. ``amount`` is at least 1.
    """

    nodes: list[Node]
    edges: list[int]
    amount: int


@dataclass
class Decomposition:
    """The paths and cycles a flow splits into.

    The paths' amounts sum to the flow's value, and for every road the amounts of the paths and
    cycles that use it sum to its flow. ``steps`` counts the roads the walks followed, including
    ones later cut off as part of a cycle.
    """

    paths: list[FlowPath] = field(default_factory=list)
    cycles: list[FlowPath] = field(default_factory=list)
    steps: int = 0

    @property
    def value(self) -> int:
        """The flow's value: the sum of the paths' amounts."""
        return sum(p.amount for p in self.paths)


def decompose_flow(
    network: FlowNetwork, s: Node, t: Node, flow: Mapping[int, int] | None = None
) -> Decomposition:
    """Split a flow on `network` from `s` to `t` into s-t paths and cycles.

    `flow` maps road ids to their flow, as in `MaxFlowResult.flow`; roads it leaves out carry 0.
    If it is None, the network's current flow is used. The network is not changed.

    Raises ValueError if the flow breaks a capacity or conservation, or if any flow enters `s`
    or leaves `t` (no flow from our max-flow algorithms does: their paths never return to s or
    pass through t).
    """
    if s == t:
        raise ValueError("source and sink must be different")
    if s not in network or t not in network:
        raise KeyError("source and sink must exist in the network")

    remaining = _check_flow(network, s, t, flow)
    out_roads: dict[Node, list[int]] = {u: [] for u in network.nodes()}
    for e, f in remaining.items():
        if f > 0:
            out_roads[network.tail(e)].append(e)
    pointer = dict.fromkeys(out_roads, 0)

    def next_road(u: Node) -> int | None:
        """The first road out of `u` that still carries flow, or None."""
        roads, i = out_roads[u], pointer[u]
        while i < len(roads) and remaining[roads[i]] == 0:
            i += 1
        pointer[u] = i
        return roads[i] if i < len(roads) else None

    result = Decomposition()

    def walk(start: Node, stop_at_t: bool) -> None:
        """Remove paths (if `stop_at_t`) and cycles found walking from `start`, until `start` has
        no flow left to follow."""
        nodes: list[Node] = [start]
        edges: list[int] = []
        position = {start: 0}
        while True:
            u = nodes[-1]
            if stop_at_t and u == t:
                amount = min(remaining[e] for e in edges)
                for e in edges:
                    remaining[e] -= amount
                result.paths.append(FlowPath(list(nodes), list(edges), amount))
                nodes, edges, position = [start], [], {start: 0}
                continue
            e = next_road(u)
            if e is None:
                # Conservation (checked above) means only the start of the walk can run out.
                assert len(nodes) == 1, "flow conservation was checked"
                return
            result.steps += 1
            v = network.head(e)
            if v in position:
                i = position[v]
                cycle_edges = edges[i:] + [e]
                amount = min(remaining[c] for c in cycle_edges)
                for c in cycle_edges:
                    remaining[c] -= amount
                result.cycles.append(FlowPath(nodes[i:] + [v], cycle_edges, amount))
                for w in nodes[i + 1 :]:
                    del position[w]
                del nodes[i + 1 :]
                del edges[i:]
            else:
                position[v] = len(nodes)
                nodes.append(v)
                edges.append(e)

    walk(s, stop_at_t=True)
    for u in network.nodes():
        if next_road(u) is not None:
            walk(u, stop_at_t=False)
    return result


def _check_flow(
    network: FlowNetwork, s: Node, t: Node, flow: Mapping[int, int] | None
) -> dict[int, int]:
    """The flow on every road, after checking it is a flow with none into s or out of t."""
    roads = list(network.edges())
    if flow is None:
        values = {e: network.flow(e) for e in roads}
    else:
        unknown = set(flow) - set(roads)
        if unknown:
            raise ValueError(f"flow names edges that aren't roads: {sorted(unknown)[:5]}")
        values = {e: flow.get(e, 0) for e in roads}

    net = dict.fromkeys(network.nodes(), 0)  # flow out minus flow in
    for e, f in values.items():
        if not 0 <= f <= network.capacity(e):
            raise ValueError(f"road {e} carries {f}, outside 0..{network.capacity(e)}")
        u, v = network.tail(e), network.head(e)
        if f and (v == s or u == t):
            raise ValueError(f"road {e} carries flow into the source or out of the sink")
        net[u] += f
        net[v] -= f
    for u, balance in net.items():
        if balance and u not in (s, t):
            raise ValueError(f"flow is not conserved at node {u!r} (out minus in = {balance})")
    return values
