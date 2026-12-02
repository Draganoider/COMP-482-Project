# The time-expanded network: cars out before the roads close

> **Draft (issue #32), written with an AI assistant. Not yet checked by the Algorithms Lead.** The
> proofs below are drafts until they are (AGENTS.md, *For AI agents specifically*).

Layer 1 gives a **rate**: the cars per hour the roads can move to the shelters. Layer 2 asks for a
**count**: how many cars reach a shelter within a horizon *T* when the fire closes roads as it
spreads ([fire-spread.md](fire-spread.md)). The standard tool is Ford and Fulkerson's
**time-expanded network** (*Flows in Networks*, 1962, chapter III): one copy of the road network
per time step, so that time becomes part of the graph and a static max flow answers the question.
Borgwardt et al. (2024) use the same construction for wildfire evacuation. Notation follows
[problem.md](problem.md) and Kleinberg and Tardos chapter 7.

## 1. Problem

**Input.**

1. The road network of layer 1: *G* = (*V*, *E*), capacities *c*<sub>*e*</sub> in cars per hour,
   homes *H* and shelters *S*.
2. A **time step** Δ (seconds) and a **horizon** of *K* steps, so *T* = *K*Δ.
3. For each road *e*, a **travel time** σ<sub>*e*</sub> ≥ 1 in whole steps:
   σ<sub>*e*</sub> = max(1, ⌈ℓ<sub>*e*</sub> / (*v*<sub>*e*</sub> Δ)⌉), with ℓ<sub>*e*</sub> its
   length and *v*<sub>*e*</sub> its speed limit. Rounding up means no car in the model drives
   faster than the limit.
4. For each road, a **closing step** *z*<sub>*e*</sub> = ⌊close(*e*) / Δ⌋, the last step at which
   a car may still arrive on it, or none if the fire never reaches it; and for each intersection
   *v*, a closing step *z*<sub>*v*</sub> from the fire's arrival at its cell, the last step at
   which a car may still wait there.
5. Optionally a **supply** *b*<sub>*h*</sub> of cars at each home; without one, every home has
   unlimited cars and only the roads limit the answer.

**The per-step capacity** of road *e* is *c*′<sub>*e*</sub> = ⌊*c*<sub>*e*</sub> Δ / 3600⌋, the
whole number of cars it takes in one step. Rounding down keeps the model within the hourly rate.

**Output.** The largest number of cars that can be at a shelter by step *K*, when every car leaves
home at step 0 or later, never enters a road faster than its per-step capacity allows, arrives on
every road no later than its closing step, and never waits at an intersection after the fire has
reached it.

## 2. The network *G*<sub>*K*</sub>

- **Nodes:** (*v*, *k*) for each intersection *v* and step *k* = 0, …, *K*; a super-source *s* and
  a super-sink *t*.
- **Road copies:** for each road *e* = (*u*, *v*) and each departure step *k* with
  *k* + σ<sub>*e*</sub> ≤ min(*K*, *z*<sub>*e*</sub>), an edge (*u*, *k*) → (*v*, *k* +
  σ<sub>*e*</sub>) of capacity *c*′<sub>*e*</sub>.
- **Holdover edges:** for each *v* and *k* < min(*K*, *z*<sub>*v*</sub>), an edge (*v*, *k*) →
  (*v*, *k* + 1) of unlimited capacity: cars waiting at *v*.
- **Terminal edges:** *s* → (*h*, 0) for each home, of capacity *b*<sub>*h*</sub> (unlimited
  without a supply); (*x*, *k*) → *t* for each shelter *x* and every step *k*, unlimited. A car
  that reaches a shelter is out.

"Unlimited" is implemented as one more than the total capacity of every other edge, as in layer 1
(problem.md section 2), so it never limits a flow.

**Size.** At most (*K* + 1)|*V*| + 2 nodes and *K*|*E*| + *K*|*V*| + |*H*| + (*K* + 1)|*S*|
edges: about *K* (|*V*| + |*E*|), as the issue says. On the Pacific Palisades network (874
intersections, 2,303 roads, 785 homes, 33 shelters) that is about 3,200 *K* edges; experiment E4
reports the measured sizes for its step and horizons.

**Pruning.** The builder drops every node (*v*, *k*) with *k* < *a*(*v*), the fewest steps to *v*
from any home, or *k* > *K* − *d*(*v*), with *d*(*v*) the fewest steps from *v* to a shelter (both
ignoring capacities and the fire). No car can be at such a node, or none there can still reach a
shelter by *K*, so no *s*–*t* path uses it: removing it, and its edges, leaves every *s*–*t* flow
and hence the max flow unchanged. For small *K* it removes most of the network.

## 3. Pseudocode

**BuildTimeExpanded**
**Input:** *G*, *H*, *S*, *K*, Δ, σ, *z*, optional *b*
**Output:** the network *G*<sub>*K*</sub>, *s*, *t*

```
1   a(v) ← Dijkstra over σ from H; d(v) ← Dijkstra over σ to S      (binary heap; for pruning)
2   alive(v, k) ← [a(v) ≤ k ≤ K − d(v)]
3   for each v ∈ V and k = 0..K with alive(v, k): add node (v, k)
4   for each road e = (u, v):
5       for k = 0 .. min(K, z_e) − σ_e:
6           if (u, k) and (v, k + σ_e) exist: add edge (u, k) → (v, k + σ_e), capacity c'_e
7   for each v ∈ V and k = 0 .. min(K, z_v) − 1:
8       if (v, k) and (v, k + 1) exist: add holdover (v, k) → (v, k + 1), unlimited
9   for each home h with (h, 0): add s → (h, 0), capacity b_h (or unlimited)
10  for each shelter x and k = 0..K with (x, k): add (x, k) → t, unlimited
11  return G_K, s, t
```

**MaxCarsOut**
**Input:** *G*<sub>*K*</sub>, *s*, *t*
**Output:** the most cars out by step *K*

```
1   return MaxFlow(G_K, s, t)                       (max-flow.md: Ford-Fulkerson or Edmonds-Karp)
```

## 4. Correctness

**Claim 1.** The value of a maximum flow in *G*<sub>*K*</sub> is the most cars that can reach a
shelter by step *K* (section 1's output).

*Proof sketch.* (≤, a flow is a schedule.) All capacities are whole numbers, so there is an
integer maximum flow (Kleinberg and Tardos 7.14). Decompose it into *ν* unit *s*–*t* paths
(flow decomposition: every integer flow is a sum of unit paths and cycles; the cycles can be
dropped without changing the value. Time never decreases along an edge, and every cycle would
need a road copy, which strictly increases time, so in fact there are none). Read each path as
one car: it starts at a home at step 0, each holdover edge is one step of waiting, each road copy
(*u*, *k*) → (*v*, *k* + σ<sub>*e*</sub>) is driving *e* from step *k*, and it ends at a shelter
by step *K*. Capacity constraints say at most *c*′<sub>*e*</sub> cars enter *e* at each step and
at most *b*<sub>*h*</sub> leave home *h*; the edges that exist enforce the closing steps. So the
flow is a feasible schedule of *ν* cars.

(≥, a schedule is a flow.) Conversely a feasible schedule of *ν* cars, each a sequence of waits
and drives from a home at step 0 to a shelter by *K*, uses only edges of *G*<sub>*K*</sub>
(those that exist are exactly the allowed moves), and summing the cars on each edge gives a flow
of value *ν* that respects every capacity. ∎

**Claim 2 (H4's no-fire bound).** With no fire, the cars out by *T* = *K*Δ are at most layer 1's
rate times *T*: *ν*(*G*<sub>*K*</sub>) ≤ *F* · *T* / 3600, with *F* the layer-1 max flow in cars
per hour. With a supply, they are also at most Σ *b*<sub>*h*</sub>.

*Proof.* Take a minimum cut (*A*, *B*) of the layer-1 network; its capacity is *F* (max-flow
min-cut), and by problem.md section 5 it contains no terminal edge, so every home is in *A* and
every shelter in *B*. In *G*<sub>*K*</sub> let *A*′ = {*s*} ∪ {(*v*, *k*) : *v* ∈ *A*}. The edges
leaving *A*′ are:

- holdover edges: none, since both ends have the same *v*;
- *s* → (*h*, 0): none, since *h* ∈ *A*;
- (*x*, *k*) → *t*: none, since *x* ∈ *B*;
- road copies of the cut roads *e* = (*u*, *v*), *u* ∈ *A*, *v* ∈ *B*: at most
  *K* + 1 − σ<sub>*e*</sub> ≤ *K* of them (because σ<sub>*e*</sub> ≥ 1), each of capacity
  *c*′<sub>*e*</sub> ≤ *c*<sub>*e*</sub> Δ / 3600.

So the cut (*A*′, *B*′) has capacity at most *K* Σ *c*<sub>*e*</sub> Δ / 3600 = *F* · *T* / 3600,
and every flow is at most every cut. For the supply, the cut *A*′ = {*s*} has capacity
Σ *b*<sub>*h*</sub>. Pruning only removes nodes, so the same cuts bound the pruned network. ∎

The bound needs σ<sub>*e*</sub> ≥ 1. With zero-step roads a road could be used at *K* + 1
departure steps, and the bound would become *F* (*T* + Δ) / 3600.

**Claim 3 (closures never help).** Closing roads or intersections earlier never raises the cars
out: it only removes edges, so every flow of the network with the fire is a flow of the network
without it. ∎

**How tight is the bound (Ford and Fulkerson's temporally repeated flows).** With unlimited supply
and no fire, Ford and Fulkerson (1958) showed that a maximum flow over time is obtained by sending
a static flow *x* along its paths at every step for as long as each path still arrives in time.
In our discrete steps this gives the exact form

  *ν*(*G*<sub>*K*</sub>) = max over static flows *x* of [ (*K* + 1) |*x*| − Σ<sub>*e*</sub>
  σ<sub>*e*</sub> *x*<sub>*e*</sub> ],

where *x* uses the per-step capacities *c*′. (Check: one road with σ = 2 and *c*′ = 2, *K* = 5
gives 6 · 2 − 2 · 2 = 8, the hand-checked case in the tests.) The subtracted term does not grow
with *K*, so as *T* grows the cars out approach the rate times *T*: the gap stays a constant, the
cars "in transit" along the routes, and the ratio to *F* · *T* tends to 1 when *c*′ loses nothing
to rounding. This exact form is stated from the literature, not proved here, and not computed by
our code (it needs min-cost flow); E4 measures the gap instead.

## 5. Running time

Let *V*′ and *E*′ be the size of *G*<sub>*K*</sub>: *V*′ ≤ (*K* + 1)|*V*| + 2 and *E*′ =
O(*K* (|*V*| + |*E*|) + |*H*| + *K*|*S*|).

- **Building:** the two Dijkstra runs are O((|*V*| + |*E*|) log |*V*|) with the binary heap of
  fire-spread.md; lines 3–10 are O(*K* (|*V*| + |*E*|)). So BuildTimeExpanded is
  O(*K* (|*V*| + |*E*|) + |*E*| log |*V*|).
- **Max flow:** Ford-Fulkerson is O(*E*′ *ν*) with *ν* ≤ *K* · *F* Δ / 3600 the value (max-flow.md);
  Edmonds-Karp is O(*V*′ *E*′²), independent of *ν*. Both grow at least quadratically in *K*,
  since *E*′ and *ν* both grow linearly in *K*.

E1 found Ford-Fulkerson faster on the Pacific Palisades network itself, and Edmonds-Karp faster on
most synthetic networks; E4 times both on the expanded network and uses the faster one.

## 6. Implementation

`src/evac/time_expanded.py`:

| Pseudocode | Code |
|---|---|
| σ<sub>*e*</sub>, *z*<sub>*e*</sub>, *c*′<sub>*e*</sub> | `travel_steps`, `closing_step`, `per_step_capacity` |
| BuildTimeExpanded | `build_time_expanded`, returning a `FlowNetwork` from `src/evac/network.py` with its size |
| Line 1 | `_earliest_steps`, Dijkstra with the `BinaryHeap` of `src/evac/fire.py` |
| MaxCarsOut | `max_cars_out`, with our own Edmonds-Karp by default or Ford-Fulkerson |
| Cars out at each step | `cars_out_by_step`, from the flow on the (*x*, *k*) → *t* edges |

Departures from the pseudocode: a home's supply edge goes through an extra node (*h*, "supply"),
because `FlowNetwork.with_super_terminals` gives every terminal edge the same unlimited capacity.
It changes no flow value.

## 7. Checked by

- `tests/test_time_expanded.py`: the max flow equals NetworkX's on the same expanded network for
  200 small random networks with random travel times, closures and supplies, with both of our
  algorithms; pruning never changes the answer; the hand-checked case (one road, travel time 2,
  horizon 5: the first cars arrive at step 2, 8 cars in all); waiting at home; supplies; closed
  roads; with no fire the cars out never exceed layer 1's rate × *T* nor the supply (H4's bound);
  closures never raise the cars out; the count never falls as the horizon grows; the size
  formula.
- Experiment E4 (`experiments/e4_fire_cost.py`) on the real network.

## 8. Limitations

- **Whole steps.** Travel times are rounded up to whole steps, so with a step much longer than a
  typical road (at the speeds E4 assumes, half the Palisades roads take under 11 seconds to drive, and only 43 of 2,303 take more than 45 seconds), routes take longer in the model
  than at the speed limit. E4 measures how much longer.
- **Free-flow travel times.** A road's travel time doesn't grow with congestion; congestion shows
  up only as the per-step capacity.
- **Everyone leaves at step 0** and follows the plan; the result is an upper bound on what real
  drivers achieve, like layer 1's.
- **Intersections** have unlimited capacity, as in layer 1.
- **No household data** (plan Q10): without a supply the homes have unlimited cars; E4's supply is
  an assumption, stated with its results.
