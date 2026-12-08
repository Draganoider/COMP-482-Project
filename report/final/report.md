<!--
FIRST DRAFT of the final report, written from the repository's own evidence (analysis/,
docs/llm-wiki/findings.md, results/, CHANGELOG.md, docs/references.md) with an AI assistant.
Every section stays with its owner to check, rewrite and approve (report/final/README.md):

  Title page, contributions, references: @nicolebonillaa (also assembly, issue #27)
  Introduction: @msoemoe18 (issue #23)
  Algorithm design / methodology: @aartigapo (issue #24)
  Results and discussion: @JuanRazoCS1 (issue #25), condensed from results_discussion.md

Rules for editing (AGENTS.md hard rule 1): every number must trace to findings.md or a file in
results/. Do not round or "improve" a number; rerun the experiment instead. The layer 2 proofs
(sections 4.6 and 4.7) are drafts until the Algorithms Lead has checked them.

Build the PDF: python report/final/build_report.py   (writes report/final/build/report.pdf)
Comments like this one are not printed.
-->

<div class="title-page" markdown="1">

# Wildfire Evacuation Planner

## Max Flow and Min Cut on the Pacific Palisades Road Network

COMP 482: Algorithms · California State University, Northridge · Fall 2026

Instructor: Misbah Hoque

| Member | Role |
|---|---|
| May Thu Soe Moe | Project Lead |
| Abigail Artiga | Algorithms Lead |
| Yevhen Mishchenko | Implementation Lead |
| Juan Razo | Experiments Lead |
| Nicole Uribe | Report and Presentation Lead |

Repository: <https://github.com/Draganoider/COMP-482-Project>

December 2026

</div>

## 1. Project contributions

<!-- Owner: @nicolebonillaa. Written from CHANGELOG.md (every line names its author) and
`git shortlog -sn`. Each member should check their own row and add what the log misses
(meetings, reviews, writing). -->

Every member contributed to the analysis, code, or experiments, and to the report. Pull requests
were merged into the team's `test` branch, with the Implementation Lead checking the code for
accuracy. The table is built from the repository's changelog, where every entry names its author.

| Member | Algorithm design and analysis | Code and tests | Experiments | Writing |
|---|---|---|---|---|
| **May Thu Soe Moe** | None | Edmonds-Karp (`edmonds_karp.py`), minimum cut (`min_cut.py`) with the brute-force checker, the closure and widening what-ifs (`what_ifs.py`), each tested against NetworkX on 1,000 seeded random networks | None | Project coordination, deadlines, submission; introduction |
| **Abigail Artiga** | Problem statement (`analysis/problem.md`); pseudocode, correctness proofs and running times of Ford-Fulkerson, Edmonds-Karp, the minimum cut and the what-ifs (`max-flow.md`, `min-cut.md`) | Pseudocode that `ford_fulkerson.py`, `edmonds_karp.py`, `min_cut.py` and `what_ifs.py` implement, including the operation counters E1 reads; the brute-force checker's definition; the hand-checked counterexamples the what-if tests use | None | Algorithm design section |
| **Yevhen Mishchenko** | Drafts of the flow decomposition, fire-spread and time-expanded analyses | Flow network and residual graph (`network.py`), random network generator, test harness and CI; flow decomposition; fire model and time-expanded network (layer 2); the map app (layer 3) | E4; the fresh-clone rerun of every experiment | README, repository documentation |
| **Juan Razo** | None | Road data download and processing (`fetch_roads.py`), the evacuation network with 33 boundary exits (`evacuation_network.py`), regression tests | E1, E2, E3 and the four capacity sensitivity analyses | Results and discussion |
| **Nicole Uribe** | None | Ford-Fulkerson (`ford_fulkerson.py`) with its operation counters, tested against NetworkX | None | Report organization, project contributions and references |

**Use of AI tools.** AI coding assistants were used and are disclosed in the repository's README
under *AI usage*. Every number in this report comes from running the code, and none was estimated.

## 2. Introduction

<!-- Owner: @msoemoe18. Rewritten by the owner in the team's Google Doc. -->

In January 2025, the Pacific Palisades wildfire in Los Angeles highlighted the challenges of
evacuating communities through limited road networks. Major roads, including Sunset Boulevard and
Pacific Coast Highway, experienced severe traffic congestion, and some residents were forced to
abandon their vehicles during evacuation [6]. This event demonstrated how road capacity and traffic
bottlenecks can affect evacuation efficiency during emergencies. Understanding these limitations is
important for improving evacuation planning and identifying roads that may restrict the movement of
vehicles.

This project, *Wildfire Evacuation Planner: Max Flow and Min Cut on the Pacific Palisades Road
Network*, investigates how graph algorithms can be used to analyze evacuation capacity. We focus on
two main research questions:

1. How many vehicles per hour can the road network theoretically move from residential areas
   toward evacuation exits, and which roads limit this capacity?
2. How do road closures, road widening, and wildfire spread affect evacuation capacity and the
   number of vehicles that can evacuate within a given time?

To answer these questions, we model the Pacific Palisades road network using data from
OpenStreetMap. Intersections are represented as vertices, and directed roads are represented as
edges with estimated vehicle capacities. We implement Ford-Fulkerson and Edmonds-Karp to calculate
maximum flow and use the minimum-cut algorithm to identify roads that limit evacuation capacity. We
also analyze individual road closures and widening scenarios by recalculating maximum flow after
each change. As an extension, we model wildfire spread using Dijkstra's algorithm and apply a
time-expanded network to estimate how many vehicles can reach evacuation exits before roads close.
Related research by Borgwardt et al. (2024) [3] also examines wildfire evacuation using
time-expanded networks.

Our main contributions include implementing and testing these graph algorithms, providing
correctness arguments and running-time analyses, and conducting reproducible experiments on
synthetic and real road networks. The experiments compare algorithm performance, identify
evacuation bottlenecks, and evaluate the effects of road changes and wildfire spread.

Our results show that the modeled Pacific Palisades network has a baseline maximum flow of 45,600
vehicles per hour, limited by 55 minimum-cut roads near the evacuation exits. However, a single
minimum cut does not identify every road closure that reduces flow or every widening that improves
capacity. When the capacity of roads leaving the study area is included, maximum flow decreases to
36,800 vehicles per hour. The time-expanded analysis further demonstrates that the static
maximum-flow rate does not necessarily represent how quickly an entire community can evacuate,
especially when each residential location has a limited number of vehicles.

## 3. Problem statement and model

<!-- Owner: @aartigapo. From analysis/problem.md. -->

**Input.** A directed graph *G* = (*V*, *E*) whose nodes are intersections and whose edges are the
directions of roads (a two-way road is two edges), each with a whole-number capacity
*c*<sub>*e*</sub> in cars per hour; a set *H* of homes and a set *S* of shelters, with
*H* ∩ *S* = ∅. Let *C* = Σ<sub>*e*</sub> *c*<sub>*e*</sub>.

**The flow network.** We add a super-source *s* with an edge (*s*, *h*) to every home and a
super-sink *t* with an edge (*x*, *t*) from every shelter, each of capacity *C* + 1.

**Output.** A maximum *s*–*t* flow *f*\* and its value *ν*(*f*\*); a minimum cut (*A*\*, *B*\*);
and its **bottleneck roads**, the roads from *A*\* to *B*\*. The answer is correct when *f*\* is
a flow, (*A*\*, *B*\*) is a cut, and *ν*(*f*\*) = *c*(*A*\*, *B*\*).

**What-ifs.** For each road *e*, the capacity lost when it is closed,
loss(*e*) = *ν*\*(*G*) − *ν*\*(*G* − *e*), and gained when it is widened by one lane of *δ* cars per
hour, gain(*e*) = *ν*\*(*G* + *δe*) − *ν*\*(*G*).

**Terminal edges are never in a minimum cut.** The cut *A* = {*s*} ∪ *H* contains only roads
(because *H* ∩ *S* = ∅), so its capacity is at most *C*, while any cut containing a terminal edge
costs at least *C* + 1. So every bottleneck the algorithms report is a real road. ∎

**The data.** The road network is a fixed OpenStreetMap snapshot of the area around Pacific
Palisades (`data/palisades_roads_snapshot.graphml`): 874 intersections and 2,303 directed roads,
about 6 km across and including part of Santa Monica. A road's capacity is 800 cars per hour per
lane in each direction, an illustrative planning figure rather than a calibrated one; 1,105 roads
have no lane count in OpenStreetMap and get an estimated one. The **homes** are the 785 residential
intersections that can reach an exit, and the **shelters** are the 33 boundary intersections where
47 roads leave the study area (`data/palisades_exit_connections.csv`). The resulting network has 876
nodes and 3,121 edges.

## 4. Algorithm design and methodology

<!-- Owner: @aartigapo. Sections 4.1–4.5 are condensed from analysis/max-flow.md and
analysis/min-cut.md (checked). Sections 4.6 and 4.7 are from analysis/fire-spread.md and
analysis/time-expanded.md, which are STILL DRAFTS for the Algorithms Lead to check. -->

### 4.1 Max flow: Ford-Fulkerson and Edmonds-Karp

For a flow *f*, the **residual graph** *G*<sub>*f*</sub> has, for each road *e* = (*u*, *v*), a
forward edge with residual capacity *c*<sub>*e*</sub> − *f*(*e*) and a backward edge (*v*, *u*)
with residual capacity *f*(*e*). An **augmenting path** is a simple *s*–*t* path of edges with
positive residual capacity. Both algorithms run the same loop and differ only in how they search:

```
MaxFlow(network, s, t)                        FindPath(G_f, s, t, D)
1  f(e) ← 0 for every edge                     1  mark s; D.add(s)
2  loop:                                       2  while D is not empty:
3      P ← FindPath(G_f, s, t, D)              3      u ← D.take()
4      if P is none: return f                  4      for each residual edge e = (u, v):
5      b ← min residual capacity on P          5          if r(e) > 0 and v is unmarked:
6      for each edge e on P:                   6              mark v; parent(v) ← e
7          r(e) ← r(e) − b                     7              if v = t: return the path to t
8          r(reverse of e) ← r(reverse of e) + b  8           D.add(v)
                                               9  return none
```

**Ford-Fulkerson** uses a stack for *D* (depth-first search); **Edmonds-Karp** uses a queue
(breadth-first search), so each augmenting path is a shortest one in edges.

**Correctness.** (1) Pushing *b* ≤ every residual capacity on *P* keeps every edge within its
capacity, and each inner node of *P* gains and loses *b*, so *f* stays a flow. (2) Each augmentation
raises *ν*(*f*) by *b* ≥ 1, because capacities are whole numbers, so the loop ends after at most
*ν*(*f*\*) augmentations. (3) When no augmenting path is left, let *A* be the nodes reachable from
*s* in *G*<sub>*f*</sub>. Every road from *A* to *B* is full and every road from *B* to *A* is
empty, so *ν*(*f*) = *c*(*A*, *B*). Since every flow is at most every cut (sum conservation over
*A*), the flow is maximum and the cut minimum: the **max-flow min-cut theorem** [1, §7.2].

**Running time.** One search and one augmentation take O(*E*): every node enters *D* once and every
residual edge is scanned once.

- **Ford-Fulkerson: O(*E* · *f*\*)**, with *f*\* the max-flow value, at most *f*\* augmentations
  of O(*E*) each.
- **Edmonds-Karp: O(*V* *E*²).** Write *d*<sub>*f*</sub>(*v*) for the number of edges on a shortest
  *s*–*v* path in *G*<sub>*f*</sub>. *Lemma 1:* augmenting along a shortest path never decreases any
  *d*<sub>*f*</sub>(*v*). *Lemma 2:* an edge (*u*, *v*) that is critical (saturated) on a path can
  only reappear after flow is pushed back along (*v*, *u*), and by then *d*(*u*) has grown by at
  least 2; since *d*(*u*) ≤ *V*, each of the 2*E* residual edges is critical at most *V*/2 times.
  Every augmentation saturates at least one edge, so there are at most *VE* augmentations of O(*E*)
  each [2, §24.2].

Ford-Fulkerson's bound grows with the flow value and Edmonds-Karp's does not, so Ford-Fulkerson can
win when *f*\* is small compared with *VE*. Experiment E1 tests this with two counters both
implementations share: augmenting paths, and residual edges scanned.

### 4.2 The minimum cut

After the max flow, a breadth-first search from *s* over edges with positive residual capacity marks
the set *A*; the bottleneck roads are the roads leaving *A*. It is correct by the theorem above and
runs in **O(*V* + *E*)**. The code also checks that the cut's capacity equals the flow value.

### 4.3 The closure and widening what-ifs

Since the max flow equals the smallest cut, every what-if can be read off the cuts:

- **Fact 1.** 0 ≤ loss(*e*) ≤ *c*<sub>*e*</sub> and 0 ≤ gain(*e*) ≤ *δ*: closing or widening *e*
  changes each cut by *c*<sub>*e*</sub> (or *δ*) or by 0.
- **Fact 2.** Closing a road of **some** minimum cut always lowers the max flow: that cut drops to
  *ν*\* − *c*<sub>*e*</sub>.
- **Fact 3.** A road on **no** minimum cut can lower it too. With roads *h*→*u* 5, *u*→*x* 10,
  *h*→*w* 5, *w*→*x* 10, the only minimum cut is {*h*→*u*, *h*→*w*} (capacity 10); closing *u*→*x*
  makes {*h*→*w*, *u*→*x*} a new cut of capacity 5. So no single cut can rank closures, and the
  experiment re-solves the network for every road.
- **Fact 4.** Widening *e* raises the max flow **exactly when *e* is on every minimum cut**. If some
  minimum cut avoids *e*, it still costs *ν*\*; if all contain *e*, each rises by *δ* and every
  other cut already cost at least *ν*\* + 1. With roads *h*→*u* 5 and *u*→*x* 5, each road is a
  minimum cut by itself, and widening either gains nothing.

Each what-if is one max-flow run per road: |*E*| runs, **O(*V* *E*³)** in all with Edmonds-Karp.
Brute force over the 2<sup>*V* − 2</sup> cuts is used only on small test networks:
O(2<sup>*V*</sup> · *E*).

### 4.4 Flow decomposition

To show the flow as car routes we split it into *s*–*t* paths (and cycles, if any), each with a
whole number of cars per hour [1, §7.1]: walk from *s* along roads that carry flow, subtract the
smallest flow on the path found, and repeat. Every subtraction empties at least one road, so there
are at most *E* paths and cycles of at most *V* steps each: **O(*V E*)**.

### 4.5 Implementation and testing

The code is Python 3.11 in the package `src/evac/`, one module per algorithm, and uses no graph
library. The network (`network.py`) keeps adjacency lists of edge ids; each road is stored with its
reverse residual edge at the neighbouring id (*e* and *e* XOR 1), so a search step costs O(degree)
and the graph O(*V* + *E*) space. Ford-Fulkerson's stack is a Python list and Edmonds-Karp's queue a
`deque`. The code follows the pseudocode above; the differences are recorded in `analysis/`.

**Testing.** The test suite (1,547 tests at the time of writing, run by continuous integration on
every change) checks:

- both max-flow algorithms against NetworkX's on 1,000 seeded random networks (NetworkX is used
  only in the tests);
- the minimum cut against brute force over all cuts on small networks;
- the what-ifs on the hand-checked counterexamples of section 4.3;
- that `src/` never imports NetworkX;
- that the layer 1 results committed in `results/` match a fresh computation.

Every experiment runs with one command listed in the README and writes its tables and plots to
`results/`; a rerun from a fresh clone reproduced every recorded value.

### 4.6 Extension: fire spread by Dijkstra's algorithm

<!-- DRAFT: from analysis/fire-spread.md, not yet checked by the Algorithms Lead. -->

The map is a grid of *N* cells of 100 m. A fire starts at an ignition cell and spreads to each of a
cell's eight neighbours; with base rate *R*<sub>0</sub>, wind strength 0 ≤ *w* < 1 and θ the angle
between the step and the wind, crossing distance *d* takes
τ = *d* / (*R*<sub>0</sub> (1 + *w* cos θ)) minutes. The time the fire reaches a cell is the shortest
path from the ignition under τ, so **Dijkstra's algorithm** computes all arrival times; it is correct
because every τ > 0 (that is why *w* < 1) [1, §4.4]. A road closes when the fire reaches any cell it
passes through. With a binary heap with a position map for decrease-key, the run is
**O(*N* log *N*)** and makes at most 10*N* heap operations, since each cell has at most eight
neighbours. The tests check the arrival times against a Bellman-Ford brute force on 300 random grids.

### 4.7 Extension: max flow on a time-expanded network

<!-- DRAFT: from analysis/time-expanded.md, not yet checked by the Algorithms Lead. -->

Layer 1 gives a **rate**; to count the **cars out by a time *T***, we copy the road network once per
time step of Δ = 45 s, *K* steps in all (*T* = *K*Δ) [4, 5]:

- a node (*v*, *k*) for each intersection *v* and step *k*;
- a **road copy** (*u*, *k*) → (*v*, *k* + σ<sub>*e*</sub>) of capacity ⌊*c*<sub>*e*</sub> Δ / 3600⌋
  for each road *e* = (*u*, *v*), with σ<sub>*e*</sub> ≥ 1 its travel time in whole steps, only
  while the fire has not closed the road;
- a **holdover** edge (*v*, *k*) → (*v*, *k* + 1) of unlimited capacity: cars waiting at *v*;
- *s* → (*h*, 0) for each home, with that home's number of cars, and (*x*, *k*) → *t* for each
  shelter and step.

**Claim 1.** The max flow of this network is the most cars that can reach a shelter by step *K*: an
integer max flow decomposes into unit paths, each of which is one car's schedule of driving and
waiting, and any feasible schedule is a flow. **Claim 2 (no-fire bound).** The cars out by *T* are
at most layer 1's rate × *T*: copying layer 1's minimum cut into every step gives a cut of capacity
at most *K* · Σ *c*<sub>*e*</sub> Δ / 3600 = rate × *T* (this needs σ<sub>*e*</sub> ≥ 1). **Claim
3.** The fire only removes edges, so it can never raise the count. The network has about
*K* (*V* + *E*) edges, and the max flow is solved with our own Ford-Fulkerson or Edmonds-Karp.

## 5. Results and discussion

<!-- Owner: @JuanRazoCS1. Condensed from report/final/results_discussion.md and findings.md;
every number is in docs/llm-wiki/findings.md. Machines: E1–E3 on an Apple M4 Mac (16 GiB,
Python 3.11.0); E4 on an AMD Ryzen AI 9 HX 370 (31 GB, Windows 11, Python 3.14.3). -->

**Hypotheses**, stated in `findings.md` before the experiments:

| | Hypothesis | Experiment | Outcome |
|---|---|---|---|
| H1 | Edmonds-Karp stays within its O(*VE*) augmentations; Ford-Fulkerson's work depends on the flow value, so it can win when flows are small | E1 | Supported on the tested inputs |
| H2 | Closing a minimum-cut road always lowers the max flow, and roads outside a minimum cut can lower it too | E2 | Partly supported |
| H3 | Widening a minimum-cut road is not always the best widening: with several minimum cuts it may change nothing | E3 | Supported |
| H4 | With no fire, cars out by *T* stay below rate × *T* and the cars that can get out, and approach the smaller; closures push it lower | E4 | Partly supported |

**Baseline.** On the Pacific Palisades network Ford-Fulkerson, Edmonds-Karp and NetworkX all give a
maximum flow of **45,600 cars per hour**, and the minimum cut is **55 roads** with the same total
capacity. Decomposed into routes, Edmonds-Karp's flow uses only **40 of the 785 homes**, and 51 of
its 55 routes are a single road into an exit. Because every home has unlimited cars in this model,
the flow is limited by the roads that feed the exits: the number says how many cars per hour the
exits can take, not how cars cross the area. Section 5.5 shows what changes when each home has a
finite number of cars.

![The baseline max flow on the map: roads coloured by the share of their capacity in use, the 55 minimum-cut roads in red, and the 33 exits in green.](../../app/screenshots/overview.png)

### 5.1 E1: Ford-Fulkerson against Edmonds-Karp

**Setup.** Random networks of 30 to 3,000 nodes, three seeds (42, 43, 44) and three maximum
capacities (10, 100, 1,000): 54 configurations, each algorithm run five times on each.

| Nodes | Ford-Fulkerson (ms) | Edmonds-Karp (ms) | Edmonds-Karp faster | FF scans / *E* | EK scans / *E* |
|---:|---:|---:|---:|---:|---:|
| 30 | 0.0522 | 0.0572 | 2 of 9 | 3.83 | 5.33 |
| 100 | 0.2290 | 0.2826 | 6 of 9 | 6.92 | 10.10 |
| 300 | 2.5800 | 1.1940 | 8 of 9 | 23.61 | 13.29 |
| 1,000 | 23.1382 | 4.3567 | 8 of 9 | 69.55 | 14.30 |
| 2,000 | 48.0163 | 9.3396 | 8 of 9 | 70.16 | 15.19 |
| 3,000 | 93.2655 | 17.4741 | 8 of 9 | 94.44 | 19.19 |

*Times are the median over the nine configurations of each configuration's median of five runs.*

Both algorithms always returned the same flow value. Edmonds-Karp was faster in 40 of the 54
configurations, and at 3,000 nodes it was 5.34 times faster with 4.9 times fewer edge scans. The
augmenting-path counts show the difference the analysis predicts: at 3,000 nodes Ford-Fulkerson
needed between 10 and 2,091 augmentations, rising with the flow value, and Edmonds-Karp between 7
and 20. Ford-Fulkerson's augmentations divided by the flow value rose from 0.0500 at 30 nodes to
0.9221 at 3,000, approaching its bound of *f*\*, while Edmonds-Karp's divided by *VE* stayed below
0.002 at every size, far under its bound.

![E1: median running time against network size, log-log.](../../results/e1/e1_max_flow.png)

On the **real network** the result reverses: Ford-Fulkerson took a median 17.5581 ms and Edmonds-Karp
27.8347 ms (Ford-Fulkerson 1.59 times faster), with 55 augmenting paths each. The flow value there is reached in few
augmentations, so Ford-Fulkerson's flow-dependent bound costs it nothing, while each breadth-first
search scans more edges (330,769 against 193,480). Both outcomes are what H1 predicts: the faster
algorithm depends on the flow value relative to *VE*. These are measurements on the tested inputs
and do not prove the worst-case bounds.

### 5.2 E2: Which road closures hurt

Each of the 2,303 roads was closed in turn and the max flow re-solved with Edmonds-Karp.

| Measurement | Result |
|---|---:|
| Closures that lower the max flow | 56 of 2,303 |
| Of which on the selected minimum cut | 55 (all 55 of its roads) |
| Largest loss | 1,600 cars/hour (3.51%), three roads |
| Lowest remaining max flow | 44,000 cars/hour |

All 55 roads of the minimum cut lower the flow when closed, as Fact 2 guarantees. One damaging road,
a Palisades Drive segment (road 4154), is **not** on the cut the algorithm returned: it belongs to a
second minimum cut of the same capacity, which a NetworkX check confirmed. So the cut one algorithm
returns does not identify every damaging closure, which is why the experiment re-solves for every
road. H2 is only partly supported: we found no damaging road outside **every** minimum cut, so
Fact 3's case did not occur on this network. No single closure stops the evacuation; the worst costs
3.51%, because 33 exits give the network many alternatives.

![E2: the roads whose closure costs the most capacity.](../../results/e2/e2_top_closures.png)

### 5.3 E3: Which road is best to widen

Each road was widened by one lane (+800 cars/hour) in turn. Only **54 of the 2,303** widenings
helped, each by exactly 800 cars/hour (to 46,400), and all 54 are on the minimum cut. The 55th
minimum-cut road, Palisades Drive segment 4284, gains **nothing**: the next segment (4154, on another
minimum cut) still limits the corridor, exactly Fact 4's situation. Two small synthetic networks show
the same effect in isolation: with a single bottleneck, widening it gains 800; with two equal
bottlenecks in series, widening either gains 0. H3 is supported: the minimum cut is the right place
to look for widenings, but being on it does not guarantee a gain.

![E3 on two synthetic networks: with two equal bottlenecks in series, widening either road gains nothing; with a single bottleneck, widening it gains 800 cars/hour.](../../results/e3/e3_widening_comparison.png)

### 5.4 How much the capacity assumptions matter

The capacities are estimates, so four sensitivity runs change them (Ford-Fulkerson, Edmonds-Karp and
NetworkX agree on every value):

| Scenario | Max flow (cars/hour) | Change |
|---|---:|---:|
| Baseline: 800 per lane, unrestricted exits | 45,600 | |
| Larger roads get more per lane (×1.0 residential to ×2.0 trunk; 408 roads, +190,400 total capacity) | 50,800 | +5,200 (11.40%) |
| Palisades Drive corridor at 600 / 1,000 / 1,200 per lane | 45,200 / 46,000 / 46,400 | −400 to +800 |
| Signalised intersections limited to 950 cars/hour | 44,300 | −1,300 (2.85%) |
| Exits limited by the 47 roads leaving the area (40,800 in total) | 36,800 | −8,800 (19.30%) |

Raising the capacity of 408 roads by 190,400 cars/hour in total raised the flow by only 5,200: the
bottleneck moves rather than disappears. The largest effect is at the boundary. The baseline lets
cars leave at an exit node without limit, but the 47 roads that actually leave the area carry only
40,800 cars/hour together, **less than the baseline's 45,600**. With that limit the flow drops to
36,800, so the baseline should be read as an upper bound, and the outbound roads are the real
bottleneck.

### 5.5 E4 (extension): how many cars get out in time, and what the fire costs

The time-expanded network uses 45-second steps and horizons of 3 to 24 minutes. Travel times come
from road lengths and speed limits. Two supplies are compared: unlimited cars at every home, and an
assumed 10 cars per home (7,850 cars). Three ignition points (north, east and west) are each run
with calm air and with a Santa Ana wind blowing south-west.

| *T* (min) | Rate × *T* | Cars out, unlimited supply | Ratio | Cars out, 10 per home (of 7,850) |
|---:|---:|---:|---:|---:|
| 3 | 2,280 | 2,160 | 0.947 | 1,120 |
| 6 | 4,560 | 4,440 | 0.974 | 1,860 |
| 12 | 9,120 | 9,000 | 0.987 | 2,670 |
| 18 | 13,680 | 13,560 | 0.991 | 3,370 |
| 24 | 18,240 | 18,120 | 0.993 | 4,000 |

**The bound holds.** In all 80 runs the cars out never exceeded rate × *T* or the cars that could
reach an exit, and a fire never raised the count (Claims 2 and 3). With unlimited supply the count
stays exactly 120 cars below rate × *T* at every horizon, so the ratio tends to 1, the constant gap
Ford and Fulkerson's theory of temporally repeated flows predicts [4]. **With 10 cars per home,
however, only 4,000 of 7,850 cars (51%) are out after 24 minutes.** The 45,600 cars/hour come almost
entirely from homes next to the exits; once they are empty, the remaining cars must cross the
interior roads, which are much slower. So the rate is a poor guide to evacuation time, and this is
the main limitation of the static model.

**The fire's cost** depends on where it burns, not on how many roads it closes. The northern fires
closed up to 198 road directions but cost nothing, because those roads lead into the hills. A calm
fire 500 m from the eastern exits cost the most with unlimited supply, **2,640 cars by 24 minutes
(14.6%)**; the same fire under a Santa Ana wind closed more roads (420 against 234) but cost about
half as much (1,360), because the wind drove it away from the exits. With 10 cars per home the
western fire under the Santa Ana wind cost the most, 600 cars (15.0%), by closing the routes that
interior homes need. H4 is partly supported: the bound and the effect of closures behave as
predicted, but with a finite supply the count does not approach the smaller bound within 24 minutes.

![E4: cars out against time, with and without each fire; the line is layer 1's rate × T.](../../results/e4/e4_cars_out.png)

**Running time on the expanded network.** At 24 minutes the network has 19,505 nodes and 70,280
edges after pruning; Ford-Fulkerson took 72.7 s (1,787 augmenting paths) and Edmonds-Karp 89.5 s
(1,808), so Ford-Fulkerson was faster at every horizon, as E1 found on the real network. Each fire's
Dijkstra run took 21–47 ms and at most 13,214 heap operations, within the 10*N* = 46,900 bound.

### 5.6 Strengths and limitations

**Strengths.** Every algorithm is our own and is tested against an independent reference or brute
force; the real network and the synthetic ones show how algorithm performance varies with network characteristics; every road was
tested for closure and widening rather than only the minimum-cut roads; every number in this report
reruns from a fresh clone with one command per experiment; and the hypotheses were stated in advance in `findings.md`, and are
reported here even where only partly supported.

**Limitations.**

- **Capacities are estimates**: 800 cars per lane per hour, with 1,105 roads missing lane data.
  Section 5.4 shows the flow moving from 36,800 to 50,800 under other
  assumptions.
- **Exits are model boundaries**, not verified safe destinations, and the baseline lets them
  discharge without limit, more than the 40,800 cars/hour the outbound roads carry.
- **Unlimited cars at every home** in layer 1 make the flow measure the exits' capacity rather than
  the neighbourhoods' (section 5.5). Households are not modelled; 10 cars per home in E4 is an
  assumption.
- **No intersections, signals, turns or congestion-dependent speeds** in the baseline; everyone
  follows the optimal plan, so every result is an upper bound on what real drivers would achieve.
- **One road direction at a time** is closed or widened; combinations were not tested.
- **The fire model is simple**: constant wind, no fuel, terrain or ember spotting, and illustrative
  parameters. E4's 45-second steps make the median trip 3.5 times longer than at the speed limit,
  which delays distant homes, so its counts are pessimistic.
- The study area includes part of Santa Monica.

### 5.7 Conclusion

Max flow and min cut answer the planning question directly: the Pacific Palisades roads can move at
most 45,600 cars per hour to the edge of the area, limited by 55 roads that feed the exits, and
fewer (36,800) once the roads leaving the area are counted. The theory predicted, and the
experiments confirmed, that one minimum cut is not enough to plan with: a closure off the returned
cut can hurt and a widening on it can be useless, so every road must be re-solved. Between the two
algorithms, Edmonds-Karp wins on large random networks, while Ford-Fulkerson wins on our road network
and its time-expanded version, where the flow is reached in few augmentations. Finally, the
time-expanded model shows that the static rate overstates how fast a neighbourhood empties: with a
realistic number of cars per home, the interior roads decide the evacuation time. Comparing the
max-flow plan with everyone driving their shortest route (planned as E5) is left for future work.

## 6. References

<!-- Owner: @nicolebonillaa. From docs/references.md: every source here must be there too. -->

1. Kleinberg, J. and Tardos, É. *Algorithm Design*. Pearson. Chapters 4 and 7.
2. Cormen, T. H. et al. *Introduction to Algorithms*, 4th edition. MIT Press. Chapter 24 (maximum flow).
3. Borgwardt, S. et al. (2024). *Evacuation Planning on Time-Expanded Networks with Integrated
   Wildfire Information*. arXiv:2410.14500.
4. Ford, L. R. and Fulkerson, D. R. (1958). Constructing maximal dynamic flows from static flows.
   *Operations Research* 6(3), 419–433.
5. Ford, L. R. and Fulkerson, D. R. (1962). *Flows in Networks*. Princeton University Press,
   chapter III.
6. FOX 11 Digital Team (2025, January 7). *Palisades fire chaos: Abandoned cars and traffic gridlock
   caught on video*. FOX 11 Los Angeles. <https://www.foxla.com/news/palisades-fire-abandoned-cars>
7. OpenStreetMap contributors. Road network of Pacific Palisades, Los Angeles, downloaded with
   OSMnx. Open Database License 1.0. <https://www.openstreetmap.org/>
8. OSMnx. <https://osmnx.readthedocs.io/>
9. Federal Highway Administration. *Simplified Highway Capacity Calculation Method*, chapters 1
   and 2, and *Traffic Signal Timing Manual*, chapter 3.
10. California Vehicle Code §22352 (prima facie speed limits).
11. Software: NetworkX (reference max flow in tests only), Matplotlib, pytest, Ruff; for the map,
    FastAPI, MapLibre GL JS, deck.gl and OpenFreeMap tiles.
