# Fire spread: arrival times by Dijkstra over map cells

> **Draft (issue #31), written with an AI assistant. Not yet checked by the Algorithms Lead.** The
> proofs below are drafts until they are (AGENTS.md, *For AI agents specifically*).

Layer 2's first half (plan *Scope*, proposal section 7): a fire starts somewhere in the area and
spreads, faster downwind. For every map cell we want the earliest time the fire reaches it, and for
every road the time it closes. Notation follows Kleinberg and Tardos §4.4 (Dijkstra) and §2.5
(heaps).

## 1. Problem

**Input.**

1. A grid of *N* square cells, each *s* metres wide. Cell (*r*, *c*) is row *r* (south to north)
   and column *c* (west to east). A set *B* of **blocked** cells that never burn (water, a
   firebreak). In the experiments *B* is empty.
2. A set *I* of **ignition** cells, burning at time 0.
3. A **base rate** *R*<sub>0</sub> > 0, the spread rate in still air, in metres per minute.
4. A constant **wind**: a unit vector *ŵ* (the direction it blows towards) and a strength
   0 ≤ *w* < 1.
5. A set of **roads**, each a polyline of points in metres (the road's OpenStreetMap geometry).

**The cell graph.** A directed graph *G*<sub>F</sub> whose nodes are the unblocked cells, with an
edge (*a*, *b*) whenever *b* is one of *a*'s eight king-move neighbours. Let *d*(*a*, *b*) be the
distance between their centres (*s* or *s*√2) and θ the angle between the step *a* → *b* and *ŵ*.
The edge's **spread time**, in minutes, is

  τ(*a*, *b*) = *d*(*a*, *b*) / ( *R*<sub>0</sub> · (1 + *w* cos θ) ).

So the fire moves at *R*<sub>0</sub>(1 + *w*) straight downwind, *R*<sub>0</sub>(1 − *w*) straight
upwind, and *R*<sub>0</sub> across the wind. Because *w* < 1, every τ(*a*, *b*) > 0. With wind,
τ(*a*, *b*) ≠ τ(*b*, *a*), which is why the graph is directed. This cosine rate is **our own
simplification**, not a borrowed fire-behaviour model such as Rothermel's (see *Limitations*).

**Output.**

1. For each cell *v*, its **arrival time** *T*(*v*): the length of a shortest path in
   *G*<sub>F</sub> from any ignition cell to *v* under the spread times, or ∞ if there is none.
2. For each road ρ, its **cells** cells(ρ) and its **closing time**
   close(ρ) = min{ *T*(*v*) : *v* ∈ cells(ρ) }, or "never" if that minimum is ∞.

**How a road is matched to its cells.** Walk each segment of the polyline and take the cell of a
point every *s*/2 metres or less, both ends included. Points outside the grid are skipped. Every
cell found really contains a point of the road; sampling at half a cell can miss a cell the road
only clips at a corner, which can make a closing time slightly late, never early.

## 2. Why shortest paths

The fire reaches *v* at the earliest time over all ways it can travel there: along a path of
cells, it arrives at each cell as soon as it has crossed the previous one, so arriving along a
path *P* takes the sum of τ over *P*'s edges, and the fire takes the fastest. That is exactly the
shortest-path distance, which is what Dijkstra's algorithm computes when all edge lengths are
non-negative.

## 3. Pseudocode

**FireArrival**
**Input:** the grid, the blocked cells *B*, the ignition cells *I*, *R*<sub>0</sub>, the wind
**Output:** *T*(*v*) for every cell the fire reaches, and the heap counters

```
1   Q ← an empty binary heap; S ← ∅                       (S: cells whose T is final)
2   for each cell i in I − B:
3       Q.insert(i, 0)
4   while Q is not empty:
5       (u, t) ← Q.extract-min()
6       T(u) ← t; add u to S
7       for each neighbour v of u with v ∉ B and v ∉ S:
8           t' ← t + τ(u, v)
9           if v ∉ Q: Q.insert(v, t')
10          else if t' < Q.key(v): Q.decrease-key(v, t')
11  return T
```

Cells never inserted have *T* = ∞.

**RoadClosing**
**Input:** *T*, the roads
**Output:** close(ρ) for every road

```
1   for each road ρ:
2       C ← cells(ρ)                                       (sampling, section 1)
3       close(ρ) ← min over v in C of T(v)                 (∞ if C is empty or none burns)
4       if close(ρ) = ∞: close(ρ) ← never
5   return close
```

## 4. Correctness

**Claim.** When FireArrival ends, *T*(*v*) is the shortest-path distance δ(*v*) from *I* to *v*
for every cell *v*, and *v* was never inserted exactly when δ(*v*) = ∞.

**Proof (Kleinberg and Tardos's induction on |*S*|, Theorem 4.14).** Add an imaginary source σ
joined to every ignition cell by an edge of length 0; then δ(*v*) is the distance from σ, and lines
2–3 are the first iteration of Dijkstra from σ. The invariant is:

> (a) for every *u* ∈ *S*, *T*(*u*) = δ(*u*); and (b) for every *v* in *Q*, its key is the length
> of a shortest path from σ to *v* whose nodes other than *v* all lie in *S* ∪ {σ}.

Initially *S* = ∅ and the keys are 0, so both hold. Suppose they hold and line 5 extracts *u* with
key *t*. By (b) there is a path of length *t* to *u*, so δ(*u*) ≤ *t*. Take any σ–*u* path *P*, and
let (*x*, *y*) be the first edge of *P* that leaves *S* ∪ {σ}. Then *y* is in *Q* (it was inserted
when *x* was finalised, or is an ignition cell), and by (b) its key is at most the length of *P*
up to *y*. Since *u* has the smallest key, *t* ≤ key(*y*) ≤ length(*P* up to *y*) ≤ length(*P*),
the last step because **every spread time is non-negative**. So *t* ≤ δ(*u*), hence *T*(*u*) =
δ(*u*), and (a) still holds after line 6. Lines 7–10 restore (b): a shortest path to a neighbour
*v* through the enlarged *S* either avoids *u* as its last step, and the key is unchanged, or ends
with the edge (*u*, *v*), and line 10 lowers the key to *t* + τ(*u*, *v*) if that is shorter.

Each cell is extracted at most once (line 7 never re-inserts a cell of *S*), so the loop ends.
Cells never inserted are not reachable from *I* through unblocked cells, so δ = ∞. ∎

The proof uses τ ≥ 0, which is why the wind strength is kept below 1: with *w* ≥ 1 the rate
upwind would be 0 or negative and τ undefined.

RoadClosing is correct by definition of close(ρ), given cells(ρ) from section 1.

## 5. Running time

Let *N* be the number of cells. Each cell has at most 8 neighbours, so *G*<sub>F</sub> has at most
8*N* edges.

- Lines 2–3: at most |*I*| ≤ *N* inserts.
- Line 5 runs at most once per cell: at most *N* extract-mins.
- Lines 7–10 run once per edge leaving an extracted cell: at most 8*N* times, each doing at most
  one insert or one decrease-key.

With a binary heap every insert, extract-min and decrease-key is O(log *N*) (the heap never holds
more than *N* cells), so FireArrival is **O(*N* + 8*N* log *N*) = O(*N* log *N*)**. The total number
of heap operations is at most *N* + *N* + 8*N* = 10*N*.

*With the alternatives:* an unsorted array makes extract-min O(*N*) and decrease-key O(1), for
O(*N*²); a Fibonacci heap would give O(8*N* + *N* log *N*), the same order here because the degree
is constant. Space is O(*N*) for *T*, the heap and its position map.

RoadClosing samples a road of length ℓ at O(ℓ / *s* + 1) points, so for roads of total length *L*
and *m* roads it is O(*L* / *s* + *m*).

## 6. Implementation

`src/evac/fire.py`:

| Pseudocode | Code |
|---|---|
| The cell graph, τ | `Grid.neighbours`, `spread_time` |
| The binary heap | `BinaryHeap`: an array heap with a position map for decrease-key; counts `inserts`, `extract_mins`, `decrease_keys` and `swaps` |
| FireArrival | `fire_arrival_times`, which also counts `relaxations` (line 8) |
| cells(ρ), RoadClosing | `road_cells`, `road_closing_times` (`None` means "never") |

Departures from the pseudocode: none in the algorithm. Arrival times are floating-point minutes,
so ties and sums are subject to rounding; the tests compare with a relative tolerance of 10⁻¹².

## 7. Checked by

- `tests/test_fire.py`: arrival times equal those of a brute-force reference (Bellman-Ford,
  relaxing every edge until nothing changes) on 300 random grids up to 9 × 9 with random winds,
  ignitions and blocked cells; with no wind, arrival time grows evenly with distance along a row
  and equals the octile distance over *R*<sub>0</sub>; every cell is inserted and extracted once;
  the heap's operation count stays within 10*N*; every road gets a closing time, and a road the
  fire never reaches never closes.
- Experiment E4 (`experiments/e4_fire_cost.py`) uses the closing times on the real network.

## 8. Limitations

- **Constant wind**, in strength and direction, over the whole area and the whole fire.
- **No fuel, terrain or moisture:** every unblocked cell burns the same way, slope doesn't speed
  the fire uphill, and nothing burns out. Real fire spread (for example Rothermel's model) depends
  on all of these.
- **No spotting:** embers carried ahead of the front, a large part of how wind-driven fires such
  as the January 2025 Palisades fire spread, are not modelled.
- **The grid shape:** with eight neighbours, still-air arrival times follow the octile distance,
  up to about 8% slower than straight-line distance in directions between the grid's axes and
  diagonals.
- **The parameters** *R*<sub>0</sub> and *w* are illustrative choices, not calibrated values;
  experiment E4 states the ones it uses.
- A road closes the moment the fire reaches any of its cells, in both directions, and stays
  closed.
