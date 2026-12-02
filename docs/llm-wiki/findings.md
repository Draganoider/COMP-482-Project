# Findings

Measurements from running **this repository's code**, newest first. Every entry needs its
conditions (see [README.md](README.md)). File an **Experiment result** issue if that's easier, then
copy the result here. The report's results section is written from this page only.

**AI assistants:** never add a number you didn't get from a run, and never fill a table with
expected values (AGENTS.md hard rule 1).

---

## Hypotheses to test

What the analysis predicts and the experiments must confirm or refute. Filled in from the proposal's
evaluation plan. Whoever answers one moves it into a dated entry under Results.

| # | Hypothesis (from the analysis) | Experiment | Status |
|---|---|---|---|
| H1 | Edmonds-Karp's augmenting-path count stays within its O(VE) bound and its time within O(VE²); Ford-Fulkerson's depends on the flow value, so it can win when flows are small | E1 | Partly supported |
| H2 | Closing a road on a minimum cut always lowers the max flow. Roads on no minimum cut can lower it too (closing one can create a new, smaller cut), so the cut alone can't rank closures and E2 re-solves for every road | E2 | Partly supported |
| H3 | Widening a min-cut road is not always the best single road to widen: with several minimum cuts it may change nothing, which brute force will show | E3 | Supported |
| H4 | With no fire, the cars out within *T* never exceed layer 1's rate × *T* or the number of households that can reach a shelter at all, and approach the smaller of the two as *T* grows (Ford and Fulkerson's temporally repeated flows give the exact form, with the routes' travel times). Road closures and a later evacuation order push it lower | E4 | Open |
| H5 | The max-flow plan never gets fewer cars out than everyone taking their shortest route, and the gap is largest when one shelter is nearest to most households | E5 | Open |

---

## Entry format

```markdown
### <short title> (YYYY-MM-DD)

**Hypothesis:** H<n>, or what you set out to learn.
**Command:** the exact command from the README, with its arguments.
**Commit:** short hash. **Machine:** CPU, RAM, OS, language version. Plugged in, nothing else running?
**Inputs:** generator or dataset, sizes, seed(s), repetitions per size.
**Result:**

| n | Algorithm A (median ms) | Algorithm B (median ms) | Ops A | Ops B |
|---|---|---|---|---|

**Plot:** `results/<file>.png`
**What it shows:** one or two sentences. Does it confirm the hypothesis? Where does it not?
**Caveats:** anything that limits it (small sizes, noisy machine, one seed).
```

---
## Results

**December 1, 2026 reproducibility note:** The updated E1-E3
and sensitivity measurements were generated using the revised
33-exit evacuation model in the working tree based on commit
`528b8e2`. The original implementation commits listed below
are retained for historical traceability. The updated model and results are recorded in commit `cd20cd6`.

### Fresh-clone rerun of every experiment (2026-12-02)

**Hypothesis:** none; issue #29 checks that the README alone takes a newcomer from clone to the
recorded results, and that every rerun reproduces them.
**Commands:** the README's *Setup*, then `pytest`, `ruff check .` and every command in its
*Running the experiments* table, each run once, one after another, from the repository root.
**Commit:** `874bf9a` (test after pull request #42) for setup, tests and the seven commands from
`fetch_roads.py` to `outbound_capacity_sensitivity.py`; then `d4ea590` (after pull request #43,
the map app) for the tests again and `export_app_data.py`.
**Machine:** AMD Ryzen AI 9 HX 370 (12 cores, 24 threads), 31 GiB RAM, Windows 11 Home
(10.0.26300), Python 3.14.3, in a new virtual environment. Plugged in when checked after the runs;
not a quiet machine (the desktop app and other applications were open). Only one operating
system was available for this check.
**Inputs:** a new `gh repo clone` into an empty folder, a new `.venv`, and
`pip install -e ".[dev]"` (OSMnx 2.2.0, NetworkX 3.7, matplotlib 3.11.2, pytest 9.2.0,
ruff 0.17.6). Committed inputs and seeds only; the live OpenStreetMap download for
`fetch_roads.py`.
**Result:** wall time with PowerShell's `Measure-Command`, and how the output compares with the
committed file, line endings ignored.

| Step | Wall time | Outcome |
|---|---:|---|
| `gh repo clone` | 2.5 s | |
| `python -m venv .venv` | 19.4 s | |
| `pip install -e ".[dev]"` | 246.5 s | Installed with no errors |
| `pytest` at `874bf9a` | 39.8 s | 280 passed (pytest reports 36.0 s) |
| `pytest` at `d4ea590` | 9.4 s | 301 passed (pytest reports 7.6 s). Why the first run was slower was not investigated |
| `ruff check .` | 0.2 s | All checks passed, at both commits |
| `e1_max_flow.py` | 252.8 s | All four CSVs match on every column except the times: the 54 configurations' max flows, the 540 runs' augmenting paths and edges scanned, and the Palisades runs (max flow 45,600; 55 augmenting paths for each algorithm; 193,480 and 330,769 edges scanned). `e1_operations.png` and `e1_augmenting_paths.png` came out byte-identical; `e1_max_flow.png` differs, as its times do |
| `e2_road_closures.py` | 230.0 s | `e2_road_closures.csv` identical (2,303 rows); plot byte-identical |
| `e3_best_road_to_widen.py` | 137.0 s | `e3_widening_gains.csv` (2,303 rows) and `e3_synthetic.csv` identical; plot byte-identical |
| `capacity_sensitivity.py` | 3.3 s | Identical: 45,600 and 50,800. The README's plain command works; the `PYTHONPATH=src:experiments` prefix in the entry below isn't needed |
| `exit_corridor_sensitivity.py` | 3.8 s | Identical: 45,200, 45,600, 46,000 and 46,400 |
| `outbound_capacity_sensitivity.py` | 3.3 s | Identical: 45,600 unrestricted, 36,800 constrained, 40,800 outbound limit |
| `fetch_roads.py` | 546.2 s | Ran; see below |
| `export_app_data.py` (at `d4ea590`) | 4.0 s | `results/app/network.json` byte-identical |

The HCM-informed snippet in the entry of that name below, run from the root of the same clone,
printed 45,600, 50,800 and 44,300 cars/hour, as recorded.

E1's times are a single run on a different machine and are not comparable with the Mac table
below; this run's median of the nine configuration medians, Ford-Fulkerson against Edmonds-Karp,
was 0.1489 against 0.2315 ms at 30 nodes, and 569.9270 against 100.4939 ms at 3,000 nodes, with
Edmonds-Karp faster in 41 of the 54 configurations (40 on the Mac). On the Palisades network the
medians were 91.3948 ms for Ford-Fulkerson and 149.6647 ms for Edmonds-Karp, so Ford-Fulkerson
was faster there, as on the Mac.

`fetch_roads.py` downloaded today's OpenStreetMap data into `data/raw/palisades_roads.graphml`.
Read with NetworkX and compared with `data/palisades_roads_snapshot.graphml`: the same 874 nodes
and 2,303 directed edges, no node attribute changed, and every edge's capacity the same. 33 edges
differ: 16 list their `lanes` values in another order and 16 their `name` values, and one
`length` differs in the last digit (below 1e-9 m). Lane lists get the default lane count whatever
their order, so no capacity changes. Its other output matches what is recorded: 1,198 edges with
lane data and 1,105 without, and the same 47 boundary crossings (inside and outside node) as
`data/palisades_exit_connections.csv`, so the same 33 exits. **OpenStreetMap has not changed
in this area since the snapshot (2026-11-21) in any way the model uses.** The script now
reports 813 residential nodes, 812 of them reaching an exit and 1 not; the 811 and 2 in the
2026-11-21 entry below came from the earlier two-exit selection. The 812 include the 27
residential nodes that are themselves exits, which the model leaves out: 812 − 27 = 785, the
model's origins.

**What it shows:** following only the README, a fresh clone installs, passes its tests and
reproduces every recorded value of E1–E3, the three sensitivity runs and the map-app export.
The README gaps found on the way (PowerShell's execution policy, running from the root, how long
each command takes, the CRLF noise in `git status` on Windows) are fixed in the pull request for
issue #29.
**Caveats:** one machine and one operating system. Each command was run once, so the times are
single measurements, not medians. The OpenStreetMap comparison holds for 2026-12-02 only.


### Flow decomposition of the baseline max flow (2026-12-02)

**Hypothesis:** none; what the max flow looks like as routes, for the map app (issue #36).
**Command:** `python experiments/export_app_data.py`
**Commit:** branch `claude/map-app-426551` off `874bf9a`, with `src/evac/decompose.py` from
this pull request. **Machine:** AMD64 Family 26 Model 36 (AuthenticAMD), Windows 11
(10.0.26300), Python 3.14.3. Not timed.
**Inputs:** the baseline evacuation network (`experiments/evacuation_network.py`, committed
snapshot, 785 homes, 33 exits); Edmonds-Karp, then `decompose_flow`. Deterministic, no seed.
**Result:**

| Quantity | Value |
|---|---|
| Max flow (cars/hour) | 45,600 |
| Minimum-cut capacity / roads | 45,600 / 55 |
| Paths in the decomposition | 55 (53 carry 800 cars/hour, 2 carry 1,600) |
| Cycles removed | 0 |
| Roads per path (home to exit) | 51 paths use 1 road, 3 use 2, 1 uses 3 |
| Roads carrying flow | 60 of 2,303 |
| Homes sending flow / exits receiving flow | 40 of 785 / 33 of 33 |

**Output:** `results/app/network.json` (700 KB).
**What it shows:** the paths sum to the max flow, as the tests require. Edmonds-Karp's max flow
uses only 40 homes, nearly all one road from an exit: every residential intersection joins *s*
with an unlimited edge, so an augmenting path can start at any home, and the breadth-first search
finds the shortest ones, which start one road from an exit. Almost every route is a single road
into an exit. So the max flow says how many cars per hour the
exits can take, not which homes they come from or how cars cross the area; the map's moving cars
show exactly that.
**Caveats:** max flows are not unique, and neither are decompositions; another max-flow algorithm
or road order can give other routes with the same value. Travel times are not modelled in layer 1,
so the map's animation speed is display-only.

### Pacific Palisades Road Network (2026-11-21)

**Hypothesis:** We wanted to see if we could download real road data from Pacific Palisades and use it for our wildfire evacuation project.

**Commands:**

```bash
python experiments/fetch_roads.py
python experiments/convert_roads.py
python experiments/create_sample.py
python -m pytest tests/test_evacuation_network.py::test_palisades_sample_matches_networkx -q
```

**Commit:** `6d1c465` (original road network and capacity validation). The reproducible road-network snapshot was added in `a143941`.

**Machine:** Mac, Python 3.11.

**Inputs:**
- Road data from OpenStreetMap using OSMnx.
- A 3 km area around Pacific Palisades.
- Estimated road capacity of 800 cars per hour for each directional lane.
- A smaller sample with 30 nodes and 55 edges for testing.

**Results:**

We downloaded the Pacific Palisades road network and found 874 nodes and 2,303 directed road edges.

Out of those edges, 1,198 had lane information and 1,105 were missing it. Because of this, we used estimated lane counts for roads that did not have that information.

We also found 813 possible starting nodes near residential roads. Out of those, 811 could reach one of our selected exits, while 2 could not.

We identified La Mesa Drive and Palisades Drive as two possible exit roads because they connect to roads outside our study area.

After assigning capacities, we converted the road network into our team's FlowNetwork format. The conversion worked, and the number of nodes and edges stayed the same.

We then created a smaller network with 30 nodes and 55 edges to test the algorithms.

For the maximum-flow test, NetworkX gave us 1,600 cars per hour. Our team's Edmonds-Karp algorithm also gave us 1,600 cars per hour. It found 1 augmenting path and scanned 117 edges.

**What it shows:** We were able to download real road data, assign capacities, and convert it into the format our project uses. We also tested our team's Edmonds-Karp algorithm and got the same answer as NetworkX for our sample.

**Caveats:** The road capacities are estimates because we do not have exact traffic information for every road. Some roads were also missing lane information. The two exit roads are only possible exits for our model, and we still need to do more testing with larger networks and different road conditions.

**Update (2026-12-01):** The original exit-selection
method described above has been superseded by an improved
boundary-crossing analysis.

The updated analysis identified 47 directed outbound
connections across 33 distinct boundary exit nodes.
La Mesa Drive was excluded because its candidate node
has no incoming directed road edges in the retained network.

The updated evacuation model connects 785 reachable
residential origins to 33 modeled boundary exits,
producing an augmented network of 876 nodes and 3,121 edges.

The original road-network snapshot remains unchanged.
The updated selection methodology and all 33 exit nodes
are documented in [experiments/README.md](../../experiments/README.md).

The original 30-node sample validation remains valid
and is separate from the updated full-network experiments.

### E1: Ford-Fulkerson vs Edmonds-Karp (Updated 2026-12-01)

**Hypothesis:** H1 predicts that Edmonds-Karp's augmenting-path count stays within O(VE), with time complexity O(VE²), while Ford-Fulkerson's work depends on the maximum-flow value and may be faster for small flows.

**Commands:**

```bash
python experiments/e1_max_flow.py
```

**Original implementation commits:** `ff9aa52` (expanded benchmark and documentation), `a7d2811` (individual measurements and updated graph).

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions during benchmarking were not recorded.

**Inputs:**
- Randomly generated directed networks with 30, 100, 300, 1,000, 2,000, and 3,000 nodes, spanning two orders of magnitude.
- Three random seeds: 42, 43, and 44.
- Maximum random edge capacities of 10, 100, and 1,000.
- An additional source-to-sink path, with each added edge assigned the selected maximum capacity.
- Five timing repetitions per network configuration, for both algorithms.
- A total of 54 synthetic network configurations and 540 algorithm executions.
- Raw augmenting-path counts, edge scans, and normalized edge scans were recorded.
- Pacific Palisades original road network: 874 nodes and 2,303 directed edges.
- Pacific Palisades augmented evacuation network: 876 nodes and 3,121 edges.
- 785 reachable residential origins connected to a super-source, with 33 boundary exit nodes connected to a super-sink.
- Estimated road capacities based on directional lane counts, using 800 cars/hour per lane.

**Results:**

We compared Ford-Fulkerson and Edmonds-Karp across 54 synthetic network configurations, using three random seeds and three capacity settings for each of six network sizes. Each algorithm was executed five times per configuration, producing 540 individual algorithm executions.

Both algorithms returned identical maximum-flow values for the paired configurations.

The table reports the median of the nine configuration-level median execution times at each network size.

| Network size | Ford-Fulkerson (ms) | Edmonds-Karp (ms) | Configurations where EK was faster |
|---|---:|---:|---:|
| 30 nodes | 0.0522 | 0.0572 | 2/9 |
| 100 nodes | 0.2290 | 0.2826 | 6/9 |
| 300 nodes | 2.5800 | 1.1940 | 8/9 |
| 1,000 nodes | 23.1382 | 4.3567 | 8/9 |
| 2,000 nodes | 48.0163 | 9.3396 | 8/9 |
| 3,000 nodes | 93.2655 | 17.4741 | 8/9 |

Edmonds-Karp was faster in 40 of the 54 configurations, while Ford-Fulkerson was faster in 14.

We also compared normalized edge scans, calculated by dividing the number of edges scanned by the total number of edges in the network. The table reports the median normalized edge-scan count at each network size.

| Network size | FF normalized scans | EK normalized scans |
|---|---:|---:|
| 30 nodes | 3.83 | 5.33 |
| 100 nodes | 6.92 | 10.10 |
| 300 nodes | 23.61 | 13.29 |
| 1,000 nodes | 69.55 | 14.30 |
| 2,000 nodes | 70.16 | 15.19 |
| 3,000 nodes | 94.44 | 19.19 |

At 3,000 nodes, Edmonds-Karp was approximately 5.34 times faster and performed approximately 4.9 times fewer normalized edge scans.

**Comparison with theoretical complexity bounds:**

We generated a second log-log graph (`results/e1/e1_operations.png`) to compare measured edge scans against theoretical upper-bound expressions.

For Ford-Fulkerson, measured edge scans were divided by `E × max_flow`, corresponding to the O(E|f*|) bound for integer capacities. For Edmonds-Karp, edge scans were divided by `V × E²`, corresponding to its O(VE²) bound.

The graph shows that Ford-Fulkerson's ratio generally increases across the tested network sizes, while Edmonds-Karp's ratio decreases. These are empirical measurements relative to asymptotic upper-bound expressions, not proofs that the algorithms achieve their worst-case bounds. The two ratios have different denominators and should not be compared directly to determine which algorithm uses fewer operations.

**Normalized augmenting-path analysis:**

We generated an additional log-log graph (`results/e1/e1_augmenting_paths.png`) using the recorded augmenting-path counts. Ford-Fulkerson's counts were divided by the maximum flow (f*), while Edmonds-Karp's counts were divided by V × E.

| Network size | FF paths / f* | EK paths / (V × E) |
|---|---:|---:|
| 30 nodes | 0.0500 | 1.8727e-3 |
| 100 nodes | 0.1000 | 1.6722e-4 |
| 300 nodes | 0.3091 | 4.0786e-5 |
| 1,000 nodes | 0.7083 | 2.6676e-6 |
| 2,000 nodes | 0.7680 | 7.5013e-7 |
| 3,000 nodes | 0.9221 | 4.4449e-7 |

Ford-Fulkerson's median normalized augmentation count approached its flow-dependent bound on larger tested networks, while Edmonds-Karp remained substantially below its O(VE) augmentation bound.

At a fixed network size of 3,000 nodes, we compared configurations with different maximum-flow values.

| Maximum flow | FF augmenting paths | EK augmenting paths |
|---:|---:|---:|
| 10 | 10 | 7 |
| 16 | 16 | 7 |
| 17 | 17 | 11 |
| 100 | 96 | 7 |
| 182 | 140 | 12 |
| 214 | 185 | 17 |
| 1,835 | 1,692 | 15 |
| 1,910 | 1,508 | 20 |
| 2,457 | 2,091 | 17 |

These measurements provide empirical evidence of Ford-Fulkerson's dependence on the maximum-flow value. Edmonds-Karp's augmentation count varied much less across the tested configurations. However, network topology, random seeds, and capacity distributions may also influence these results. The measurements are consistent with the theoretical bounds but do not prove them.

**Pacific Palisades evacuation network:**

The updated augmented evacuation network contains 876 nodes
and 3,121 edges, including 785 super-source connections and
33 super-sink connections.

Both algorithms returned a maximum flow of 45,600 cars/hour.

| Algorithm | Median execution time | Augmenting paths | Edges scanned (first run) |
|---|---:|---:|---:|
| Ford-Fulkerson | 17.5581 ms | 55 | 193,480 |
| Edmonds-Karp | 27.8347 ms | 55 | 330,769 |

Ford-Fulkerson was approximately 1.59 times faster than
Edmonds-Karp on this particular road-network benchmark.

NetworkX independently confirmed the maximum-flow result
of 45,600 cars/hour.

These results represent idealized modeled throughput from
residential origins to 33 boundary exit nodes under
unrestricted exit discharge assumptions.

**Plots:** `results/e1/e1_max_flow.png` (execution times) and `results/e1/e1_operations.png` (edge scans relative to theoretical bounds), and `results/e1/e1_augmenting_paths.png` (normalized augmenting paths).

**CSV Files:** `results/e1/e1_max_flow.csv`, `results/e1/e1_palisades.csv`, `results/e1/e1_max_flow_runs.csv`, and `results/e1/e1_palisades_runs.csv`

**What it shows:** The results provide empirical support for H1. At 3,000 nodes, Ford-Fulkerson's augmentation count generally increased with maximum flow, ranging from 10 to 2,091 augmentations, while Edmonds-Karp required only 7 to 20 augmentations. The normalized operation counts were consistent with the theoretical complexity bounds. Edmonds-Karp was faster in 40 of 54 synthetic configurations, while Ford-Fulkerson remained competitive at smaller flow values. These measurements support H1 for the tested inputs, but do not establish general asymptotic complexity bounds.

**Caveats:** The synthetic experiments used three seeds,
three maximum-capacity settings, and six network sizes,
spanning 30 to 3,000 nodes. Each generated network included
an additional source-to-sink path to guarantee connectivity,
which may influence algorithm performance. The measurements
are specific to the tested inputs and implementations and
do not prove worst-case asymptotic complexity.

Road capacities are estimates, including assumptions for
missing and ambiguous lane data. The downloaded study area
includes parts of Santa Monica. The model connects 785
reachable residential origins to 33 modeled boundary exits.

The artificial terminal connections do not account for
actual household demand, travel times, congestion, wildfire
progression, or verified evacuation safety. The baseline
also assumes unrestricted discharge at the boundary exits.

The maximum flow of 45,600 cars/hour is therefore an
idealized modeled throughput, not a validated evacuation
forecast.

### E2: Road Closure Analysis (Updated 2026-12-01)

**Hypothesis:** We wanted to find out which road closures would have the biggest effect on evacuation capacity and whether those roads were part of the minimum cut.

**Command:**

```bash
python experiments/e2_road_closures.py
```

**Original implementation commit:** `8abd041` (evacuation model, experiment code, and recorded results).

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions during benchmarking were not recorded.


**Inputs:**
- Pacific Palisades original road network: 874 nodes and 2,303 directed road edges.
- Augmented evacuation network: 876 nodes and 3,121 edges, including artificial super-source and super-sink connections.
- 785 reachable residential origins were connected to the super-source.
- 33 modeled boundary exits were connected to the super-sink.
- Source: `s` (super-source).
- Sink: `t` (super-sink).
- Estimated road capacity of 800 cars/hour per directional lane, with assumptions for missing lane information.
- All 2,303 physical directed road edges were tested individually.
- Each road closure was simulated by setting the selected edge's capacity to zero and recalculating maximum flow using Edmonds-Karp.
- Artificial super-terminal connections were excluded from the road-closure tests.


**Results:**

The baseline maximum flow was 45,600 cars/hour, matching
the minimum-cut capacity of 45,600 cars/hour. The selected
minimum cut contained 55 directed road edges.

| Measurement | Result |
|---|---:|
| Directed road closures tested | 2,303 |
| Closures reducing maximum flow | 56 |
| Closures with no capacity loss | 2,247 |
| Selected minimum-cut roads causing loss | 55 |
| Roads outside selected cut causing loss | 1 |
| Largest capacity loss (cars/hour) | 1,600 |
| Lowest remaining maximum flow | 44,000 |
| Largest percentage loss | 3.51% |

The three most damaging individual road closures were:

| Road Edge ID | Capacity Lost (cars/hour) | In Selected Minimum Cut? |
|---|---:|---|
| 3870 | 1,600 | Yes |
| 4154 | 1,600 | No |
| 4284 | 1,600 | Yes |

No individual directed-road closure reduced maximum flow
to zero.

Roads 4154 and 4284 are consecutive Palisades Drive
segments, each with a capacity of 1,600 cars/hour.

Additional NetworkX verification confirmed that both
roads belong to minimum cuts of capacity 45,600.
This establishes the existence of alternative minimum cuts.

**Plot:** `results/e2/e2_top_closures.png`

**CSV:** `results/e2/e2_road_closures.csv`

**What it shows:** H2 is partly supported. All 55 roads
in the selected minimum cut reduced maximum flow when
closed individually. Road 4154 was outside the selected
cut but belonged to an alternative minimum cut.

No damaging closure outside every minimum cut was
demonstrated. Therefore, examining only one minimum cut
is insufficient to identify every damaging road closure.

**Caveats:** Road capacities are provisional estimates.
The model connects 785 reachable residential origins to
33 modeled boundary exits and includes parts of Santa Monica.

The baseline assumes unrestricted boundary discharge.
The exits are not verified safe evacuation destinations.

Each directed road edge was closed independently.
Simultaneous closures, actual household demand, traffic
queues, travel times, and wildfire progression were not
modeled. These results describe idealized network
throughput rather than real-world evacuation outcomes.

### E3: Best Road to Widen (Updated 2026-12-01)

**Hypothesis:** We wanted to find out which road would improve evacuation capacity the most if we added one lane. We also wanted to see whether roads in the minimum cut were always the best ones to widen.

**Command:**

```bash
python experiments/e3_best_road_to_widen.py
```

**Original implementation commit:** `8abd041` (evacuation model, experiment code, and recorded results).

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions during benchmarking were not recorded.

**Inputs:**
- Pacific Palisades original road network: 874 nodes and 2,303 directed road edges.
- Augmented evacuation network: 876 nodes and 3,121 edges, including artificial super-source and super-sink connections.
- The same 785 reachable residential origins and 33 modeled boundary exits used in E1 and E2.
- Source: `s` (super-source).
- Sink: `t` (super-sink).
- Each of the 2,303 physical directed road edges was widened independently by adding 800 cars/hour of capacity, representing one hypothetical directional lane.
- Maximum flow was recalculated after each widening using Edmonds-Karp.
- Artificial super-terminal edges were excluded from widening tests.
- Synthetic networks were also tested to compare single-bottleneck and multiple-bottleneck situations.


**Results:**

The updated Pacific Palisades evacuation network had a
baseline maximum flow of 45,600 cars/hour, matching its
minimum-cut capacity. The selected minimum cut contained
55 directed road edges.

| Measurement | Result |
|---|---:|
| Directed road widenings tested | 2,303 |
| Roads with positive capacity gain | 54 |
| Roads with zero capacity gain | 2,249 |
| Largest capacity gain (cars/hour) | 800 |
| Maximum flow after best widening | 46,400 |
| Best widening candidates in selected cut | 54/54 |
| Selected minimum-cut roads with zero gain | 1 |

All 54 beneficial road widenings increased maximum flow
by 800 cars/hour and belonged to the selected minimum cut.

Road 4284 belonged to the selected minimum cut. Increasing
its capacity from 1,600 to 2,400 cars/hour produced no
improvement in maximum flow because road 4154 remained
a limiting bottleneck along the Palisades Drive corridor.

Additional NetworkX verification confirmed that roads
4154 and 4284 belong to minimum cuts of equal capacity,
establishing the existence of multiple minimum cuts.

We also tested synthetic networks to investigate how
multiple bottlenecks affect widening gains.

| Network | Original Maximum Flow (cars/hour) | Best Widening Gain (cars/hour) |
|---|---:|---:|
| Pacific Palisades evacuation network | 45,600 | 800 |
| Equal bottlenecks | 100 | 0 |
| Single bottleneck | 100 | 800 |

In the equal-bottleneck synthetic network, widening
one road did not improve maximum flow because another
bottleneck remained.

In the single-bottleneck synthetic network, widening
the limiting road increased maximum flow by 800 cars/hour.

**Plot:** `results/e3/e3_widening_comparison.png`

**CSV Files:** `results/e3/e3_widening_gains.csv` and
`results/e3/e3_synthetic.csv`

**What it shows:** H3 is supported. All 54 beneficial
widenings belonged to the selected minimum cut, but
one of its 55 roads produced no improvement.

The real-network and synthetic experiments demonstrate
that minimum-cut membership is useful for identifying
widening candidates but does not guarantee an increase
in maximum flow when alternative minimum cuts exist.

**Caveats:** Adding one directional lane is modeled
as an increase of 800 cars/hour. This is an estimated
capacity improvement, not a measured traffic rate.

Each directed road edge was widened independently.
The model connects 785 reachable residential origins
to 33 modeled boundary exits and includes parts of
Santa Monica.

The baseline assumes unrestricted boundary discharge.
Actual traffic demand, travel times, congestion,
wildfire progression, and physical road-widening
feasibility were not modeled.

These results describe hypothetical network capacity
improvements rather than verified engineering or
evacuation recommendations.

### Road-Capacity Sensitivity Analysis (Updated 2026-12-01)

**Original implementation commit:** `34faa0b`

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions were not recorded.

**Purpose:** Evaluate whether alternative road-capacity assumptions change the modeled maximum evacuation flow.

**Command:**
```bash
PYTHONPATH=src:experiments python experiments/capacity_sensitivity.py
```

**Inputs:** The committed Pacific Palisades road-network snapshot with 874 original nodes and 2,303 directed road edges. Both scenarios use the same augmented network of 876 nodes and 3,121 edges.

**Method:** The baseline retains the original estimated road capacities of 800 cars/hour per directional lane. The alternative scenario applies illustrative multipliers based on road classification: 1.00 for residential and unclassified roads, 1.25 for tertiary roads and links, 1.50 for secondary roads and links, 1.75 for primary roads, and 2.00 for trunk roads and links.

**Results:**

| Measurement | Baseline | Road-type scenario |
|---|---:|---:|
| Maximum flow (cars/hour) | 45,600 | 50,800 |
| Network nodes | 876 | 876 |
| Network edges | 3,121 | 3,121 |

The alternative scenario increased the capacities of 408 physical directed road edges, adding 190,400 cars/hour to the sum of individual road-edge capacities. Maximum flow increased by 5,200 cars/hour, or 11.40%.

**CSV File:** `results/capacity_sensitivity.csv`

**What it shows:** The modeled evacuation throughput is sensitive to the road-capacity assumptions. Increasing capacities on multiple roads does not produce an equivalent increase in overall maximum flow because network bottlenecks continue to restrict throughput.

**Caveats:** The road-type multipliers are illustrative
sensitivity assumptions, not Highway Capacity Manual-calibrated
values.

Both scenarios use 785 reachable residential origins and
33 modeled boundary exits with unrestricted discharge.
The downloaded study area includes parts of Santa Monica.

The model does not capture actual evacuation demand,
intersection delays, traffic queues, or changing wildfire
conditions. These results should not be interpreted as
validated real-world evacuation capacity.

### Exit-Corridor Capacity Sensitivity Analysis (Updated 2026-12-01)

**Original implementation commit:** `24dc5d8`

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions were not recorded.

**Purpose:** Evaluate how alternative road-capacity assumptions affect the maximum evacuation flow through the selected Palisades Drive exit corridor.

**Method:** The experiment identified two consecutive directed road edges on Palisades Drive, both with a baseline modeled capacity of 1,600 vehicles/hour. Each edge was assigned an alternative capacity based on two estimated directional lanes and hypothetical per-lane capacities of 600, 800, 1,000, and 1,200 vehicles/hour. Both edges were modified together while all other road capacities remained unchanged.

**Command:**

`python experiments/exit_corridor_sensitivity.py`

**Results:**

| Assumed capacity per lane | Corridor edge capacity | Maximum flow |
|---|---:|---:|
| 600 vehicles/hour | 1,200 | 45,200 |
| 800 vehicles/hour | 1,600 | 45,600 |
| 1,000 vehicles/hour | 2,000 | 46,000 |
| 1,200 vehicles/hour | 2,400 | 46,400 |

**CSV File:** `results/exit_corridor_sensitivity.csv`

**Findings:** Unlike the previous single-exit model,
the updated evacuation network does not depend exclusively
on the Palisades Drive corridor.

Doubling the capacity of both corridor segments from
1,200 to 2,400 vehicles/hour increased overall maximum
flow from 45,200 to 46,400 vehicles/hour, an increase
of approximately 2.65%.

The results also help explain the E3 findings.
Widening either of the two consecutive corridor segments
individually produced no improvement, while increasing
both capacities together increased maximum flow.

**Limitations:** The tested capacities are hypothetical
sensitivity values, not observed traffic measurements
or Highway Capacity Manual-calibrated estimates.

The updated network uses 785 reachable residential
origins and 33 modeled boundary exits with unrestricted
boundary discharge. The study area includes parts
of Santa Monica.

Actual traffic demand, signal timing, intersection
operations, queues, travel times, and wildfire
progression are not modeled in this experiment.

The results should not be interpreted as validated
real-world evacuation capacity.

### HCM-Informed Intersection Sensitivity (2026-12-01)

**Purpose:** Evaluate how illustrative signalized intersection
capacity constraints affect modeled evacuation throughput.

**Commit:** `cd20cd6` (updated evacuation model and results).

**Machine:** Apple M4 Mac, 16 GiB RAM, Python 3.11.0.

**Reproduction command (from the repository root):**

    python - <<'PYCODE'
    from experiments.evacuation_network import build_evacuation_network
    from evac.edmonds_karp import edmonds_karp

    for scenario in ("baseline", "road_type", "hcm_informed"):
        network, source, sink = build_evacuation_network(scenario)
        result = edmonds_karp(network, source, sink)
        print(f"{scenario}: {result.value:,} cars/hour")
    PYCODE

**Expected output:**

    baseline: 45,600 cars/hour
    road_type: 50,800 cars/hour
    hcm_informed: 44,300 cars/hour

**Method:** Signalized intersections are represented by
separate entry and exit nodes connected by a capacity-limited
edge. The assumed parameters are one directional lane,
a saturation flow of 1,900 cars/hour/lane, and a green-time
ratio of 0.5, resulting in an intersection capacity of
950 cars/hour.

**Results:**

| Scenario | Maximum flow (cars/hour) |
|---|---:|
| Baseline | 45,600 |
| HCM-informed | 44,300 |
| Capacity reduction | 1,300 |
| Percentage reduction | 2.85% |

Ford-Fulkerson, Edmonds-Karp, and NetworkX agreed on
the HCM-informed maximum flow of 44,300 cars/hour.

**What it shows:** Introducing illustrative intersection
constraints reduces modeled evacuation throughput.

**Caveats:** The intersection capacities are not calibrated
against measured traffic volumes or actual signal timing.
This scenario does not represent a complete HCM analysis.

### Outbound Boundary-Capacity Sensitivity (2026-12-01)

**Purpose:** Evaluate the effect of limiting discharge
at the 33 modeled boundary exits.

**Commit:** `cd20cd6` (outbound-capacity experiment and results).

**Machine:** Apple M4 Mac, 16 GiB RAM, Python 3.11.0.

**Command:**

    python experiments/outbound_capacity_sensitivity.py

**Inputs:**

- Committed Pacific Palisades road-network snapshot.
- 785 reachable residential origins.
- 33 modeled boundary exit nodes.
- 47 directed outbound road connections preserved in
  data/palisades_exit_connections.csv.

**Method:** Estimated outbound road capacities are
aggregated at each boundary exit. Capacity-limited
connections to artificial outside nodes are added before
constructing the super-sink.

The baseline network and original road snapshot remain
unchanged.

**Results:**

| Measurement | Result |
|---|---:|
| Boundary exit nodes | 33 |
| Directed outbound connections | 47 |
| Combined estimated outbound capacity | 40,800 |
| Unrestricted baseline maximum flow | 45,600 |
| Constrained maximum flow | 36,800 |
| Capacity reduction | 8,800 |
| Percentage reduction | 19.30% |

**CSV File:** `results/outbound_capacity_sensitivity.csv`

Ford-Fulkerson, Edmonds-Karp, and NetworkX independently
returned the same constrained maximum flow of 36,800
cars/hour.

**What it shows:** Modeled evacuation throughput is
sensitive to the assumed discharge capacity at the
study-area boundary. The unrestricted baseline produces
a higher maximum flow than the constrained scenario.

**Caveats:** Outbound capacities use provisional
lane-capacity assumptions. The model does not account
for downstream congestion, actual evacuation demand,
travel times, or wildfire progression.

The downloaded study area includes parts of Santa Monica.
Boundary exits are not verified safe evacuation destinations.
This additional sensitivity experiment does not replace
the E1-E3 baseline results.

### Roadway Capacity Methodology and Data Limitations

The baseline model assumes 800 vehicles/hour per directional
lane. This is a provisional modeling assumption, not a
field-calibrated Highway Capacity Manual (HCM) estimate.

#### Missing Lane-Count Defaults

The baseline uses the same fallback lane-count rule for every
OpenStreetMap road classification, rather than assigning
different defaults by road type.

| Road type | Missing-lane default |
| --- | --- |
| Residential | 1 lane if one-way; 2 total lanes if two-way |
| Tertiary and tertiary links | Same rule |
| Secondary and secondary links | Same rule |
| Primary | Same rule |
| Trunk and trunk links | Same rule |
| Unclassified | Same rule |

For two-way roads, the model assumes an equal lane split
between directions, with at least one lane per direction.

The baseline also uses these defaults when lane information
is ambiguous or cannot be parsed.

Every estimated directional lane receives a capacity of
800 vehicles/hour, regardless of road type.

This value is an explicit simplification for the algorithms
experiments. It is not attributed to a specific HCM edition
or table. FHWA references provide engineering context,
not validation of the 800-vehicle assumption.

A lane-data audit of 2,303 directed road edges found:
- 1,124 edges with a single reported lane count
- 74 edges with multiple lane-count values
- 1,105 edges with missing lane counts

An intersection-control audit identified 27 tagged traffic-signal
nodes and 60 tagged stop-sign nodes. Traffic-control information
was unreported for 715 of the 874 network nodes.

The two limiting Palisades Drive edges have reported total lane
counts of 2 (one-way) and 4 (two-way). The model assigns two
directional lanes to each edge, assuming an even lane split
for the two-way segment. Neither edge reports speed limits,
road width, turn-lane details, or traffic-control information
at its endpoints.

FHWA's simplified capacity methodology considers facility
type, lane configuration, traffic controls, and operating
conditions. The available OpenStreetMap snapshot does not
contain sufficient information to produce a calibrated
HCM capacity estimate for the Palisades Drive bottleneck.

A separate HCM-informed scenario represents tagged traffic
signals using assumed saturation flow and effective green-time
ratios. Its intersection constraints are illustrative and do
not represent calibrated lane-group or turning-movement
capacities.

The exit-corridor experiment above evaluates sensitivity
to different hypothetical capacity assumptions. These results
are useful for comparing network behavior but should not be
interpreted as validated real-world evacuation throughput.

References:
- FHWA Simplified Highway Capacity Calculation Method:
  https://www.fhwa.dot.gov/policyinformation/pubs/pl18003/chap02.cfm
- FHWA Traffic Signal Timing Manual, Chapter 3:
  https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter3.htm
