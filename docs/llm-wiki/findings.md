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

### E1: Ford-Fulkerson vs Edmonds-Karp (Updated 2026-11-30)

**Hypothesis:** H1 predicts that Edmonds-Karp's augmenting-path count stays within O(VE), with time complexity O(VE²), while Ford-Fulkerson's work depends on the maximum-flow value and may be faster for small flows.

**Commands:**

```bash
python experiments/e1_max_flow.py
```

**Commits:** `ff9aa52` (expanded benchmark and documentation), `a7d2811` (individual measurements and updated graph).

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
- Pacific Palisades augmented evacuation network: 876 nodes and 3,115 edges.
- Residential intersections connected to a super-source, with one reachable candidate exit connected to a super-sink.
- Estimated road capacities based on directional lane counts, using 800 cars/hour per lane.

**Results:**

We compared Ford-Fulkerson and Edmonds-Karp across 54 synthetic network configurations, using three random seeds and three capacity settings for each of six network sizes. Each algorithm was executed five times per configuration, producing 540 individual algorithm executions.

Both algorithms returned identical maximum-flow values for the paired configurations.

The table reports the median of the nine configuration-level median execution times at each network size.

| Network size | Ford-Fulkerson (ms) | Edmonds-Karp (ms) | Configurations where EK was faster |
|---|---:|---:|---:|
| 30 nodes | 0.0514 | 0.0548 | 2/9 |
| 100 nodes | 0.2151 | 0.2623 | 6/9 |
| 300 nodes | 2.3536 | 1.0595 | 8/9 |
| 1,000 nodes | 21.9560 | 3.9637 | 8/9 |
| 2,000 nodes | 48.5850 | 8.6874 | 8/9 |
| 3,000 nodes | 91.3830 | 17.6776 | 8/9 |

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

At 3,000 nodes, Edmonds-Karp was approximately 5.2 times faster and performed approximately 4.9 times fewer normalized edge scans.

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
| 2,000 nodes | 0.7680 | 7.5010e-7 |
| 3,000 nodes | 0.9221 | 4.4450e-7 |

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

The augmented evacuation network contained 876 nodes and 3,115 edges, including the artificial super-source and super-sink connections.

Both algorithms returned a maximum flow of 1,600 cars/hour.

| Algorithm | Median execution time |
|---|---:|
| Ford-Fulkerson | 1.0188 ms |
| Edmonds-Karp | 1.4002 ms |

These results represent the maximum modeled throughput from residential intersections to one reachable candidate exit, not an estimate of the number of residents who could safely evacuate per hour.

**Plots:** `results/e1/e1_max_flow.png` (execution times) and `results/e1/e1_operations.png` (edge scans relative to theoretical bounds), and `results/e1/e1_augmenting_paths.png` (normalized augmenting paths).

**CSV Files:** `results/e1/e1_max_flow.csv`, `results/e1/e1_palisades.csv`, `results/e1/e1_max_flow_runs.csv`, and `results/e1/e1_palisades_runs.csv`

**What it shows:** The results provide empirical support for H1. At 3,000 nodes, Ford-Fulkerson's augmentation count generally increased with maximum flow, ranging from 10 to 2,091 augmentations, while Edmonds-Karp required only 7 to 20 augmentations. The normalized operation counts were consistent with the theoretical complexity bounds. Edmonds-Karp was faster in 40 of 54 synthetic configurations, while Ford-Fulkerson remained competitive at smaller flow values. These measurements support H1 for the tested inputs, but do not establish general asymptotic complexity bounds.

**Caveats:** The synthetic experiments used three seeds, three maximum-capacity settings, and six network sizes, spanning 30 to 3,000 nodes. Each generated network included an additional source-to-sink path to guarantee connectivity, which may influence algorithm performance. The results are specific to these generated networks and implementations. Road capacities in the Pacific Palisades model are estimates, including assumptions for missing and ambiguous lane data. The evacuation model connects reachable residential intersections to a super-source and uses one provisional candidate exit connected to a super-sink. The artificial terminal connections do not represent actual traffic demand, travel times, congestion dynamics, or confirmed evacuation safety. The 1,600 cars/hour maximum flow is therefore an idealized modeled throughput, not a validated evacuation forecast.

### E2: Road Closure Analysis (Updated 2026-11-30)

**Hypothesis:** We wanted to find out which road closures would have the biggest effect on evacuation capacity and whether those roads were part of the minimum cut.

**Command:**

```bash
python experiments/e2_road_closures.py
```

**Commit:** `8abd041` (evacuation model, experiment code, and recorded results).

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions during benchmarking were not recorded.


**Inputs:**
- Pacific Palisades original road network: 874 nodes and 2,303 directed road edges.
- Augmented evacuation network: 876 nodes and 3,115 edges, including artificial super-source and super-sink connections.
- Residential intersections that can reach the selected candidate exit were connected to the super-source.
- One provisional candidate exit on Palisades Drive was connected to the super-sink.
- Source: `s` (super-source).
- Sink: `t` (super-sink).
- Estimated road capacity of 800 cars/hour per directional lane, with assumptions for missing lane information.
- All 2,303 physical directed road edges were tested individually.
- Each road closure was simulated by setting the selected edge's capacity to zero and recalculating maximum flow using Edmonds-Karp.
- Artificial super-terminal connections were excluded from the road-closure tests.


**Results:**

The baseline maximum flow was 1,600 cars/hour, matching the minimum-cut capacity of 1,600 cars/hour. The original minimum cut contained one directed road edge.

We independently simulated the closure of all 2,303 physical directed road edges and recalculated maximum flow after each closure.

| Road Edge ID | Capacity Lost (cars/hour) | In Original Minimum Cut? |
|---|---:|---|
| 4154 | 1600 | No |
| 4284 | 1600 | Yes |

Closing either of these roads reduced the modeled maximum flow from 1,600 cars/hour to zero.

Road 4284 belonged to the original minimum cut. Road 4154 was not part of that particular minimum cut, but its closure also eliminated all modeled flow.

The other 2,301 directed road edges produced zero capacity loss when closed individually.

These findings show that examining only one original minimum cut is insufficient to identify every road whose closure can reduce evacuation throughput.


**Plot:** `results/e2/e2_top_closures.png`

**CSV:** `results/e2/e2_road_closures.csv`

**What it shows:** Some roads outside the original minimum cut can still cause a large decrease in maximum flow when closed. This means checking only the original minimum cut is not enough to identify every road that could affect evacuation capacity.


**Caveats:** Road capacities are estimates based on directional lane counts, with assumptions for missing lane information. The model uses 811 reachable residential starting nodes connected to a super-source and one provisional candidate exit connected to a super-sink. The exit has not been independently verified as a safe evacuation destination. Each directed road edge was closed separately, so closing both directions of a physical street could have a different effect. The model does not incorporate actual household demand, traffic queues, travel times, fire progression, or simultaneous road closures. These results describe idealized network throughput rather than real-world evacuation outcomes.

### E3: Best Road to Widen (Updated 2026-11-30)

**Hypothesis:** We wanted to find out which road would improve evacuation capacity the most if we added one lane. We also wanted to see whether roads in the minimum cut were always the best ones to widen.

**Command:**

```bash
python experiments/e3_best_road_to_widen.py
```

**Commit:** `8abd041` (evacuation model, experiment code, and recorded results).

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions during benchmarking were not recorded.

**Inputs:**
- Pacific Palisades original road network: 874 nodes and 2,303 directed road edges.
- Augmented evacuation network: 876 nodes and 3,115 edges, including artificial super-source and super-sink connections.
- The same 811 reachable residential starting nodes and one provisional candidate exit used in E1 and E2.
- Source: `s` (super-source).
- Sink: `t` (super-sink).
- Each of the 2,303 physical directed road edges was widened independently by adding 800 cars/hour of capacity, representing one hypothetical directional lane.
- Maximum flow was recalculated after each widening using Edmonds-Karp.
- Artificial super-terminal edges were excluded from widening tests.
- Synthetic networks were also tested to compare single-bottleneck and multiple-bottleneck situations.


**Results:**

The Pacific Palisades evacuation network had a baseline maximum flow of 1,600 cars/hour, matching its minimum-cut capacity. The original minimum cut contained one directed road edge.

We independently tested widening all 2,303 physical directed road edges by adding 800 cars/hour of capacity to each edge.

None of the 2,303 individual road widenings increased the maximum flow. Every tested road produced a capacity gain of zero.

Road 4284 was part of the original minimum cut. Its capacity increased from 1,600 to 2,400 cars/hour, but the network's maximum flow remained 1,600 cars/hour.

We also tested synthetic networks to investigate how multiple bottlenecks affect widening gains.

| Network | Original Maximum Flow (cars/hour) | Best Widening Gain (cars/hour) |
|---|---:|---:|
| Pacific Palisades evacuation network | 1600 | 0 |
| Equal bottlenecks | 100 | 0 |
| Single bottleneck | 100 | 800 |

In the equal-bottleneck synthetic network, widening one road did not improve maximum flow because another bottleneck remained.

In the single-bottleneck synthetic network, widening the limiting road increased maximum flow by 800 cars/hour.

These results show that increasing the capacity of one minimum-cut road does not necessarily increase total network throughput. Other bottlenecks may continue to limit the maximum flow.

**Plot:** `results/e3/e3_widening_comparison.png`

**CSV Files:** `results/e3/e3_widening_gains.csv` and `results/e3/e3_synthetic.csv`


**What it shows:** The results support H3 by demonstrating that widening a road in the original minimum cut does not guarantee an increase in maximum flow. In the Pacific Palisades evacuation network, none of the 2,303 individual road widenings improved throughput. The synthetic tests show why: widening one bottleneck may have no effect when another bottleneck still limits the network. However, widening a single limiting bottleneck can improve maximum flow when no other bottleneck prevents the increase.

**Caveats:** The experiment assumes that adding one directional lane increases a road's capacity by 800 cars/hour, which is an estimated value rather than a measured improvement. Only one directed road edge was widened at a time; combinations of road improvements were not evaluated. The evacuation model uses 811 reachable residential starting nodes and one provisional candidate exit, with idealized super-terminal connections. Actual traffic demand, travel times, congestion, fire progression, and physical road-widening feasibility were not modeled. Therefore, zero widening gain in this experiment does not mean that real road improvements would provide no evacuation benefit.

### Road-Capacity Sensitivity Analysis (2026-11-30)

**Commit:** `34faa0b`

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions were not recorded.

**Purpose:** Evaluate whether alternative road-capacity assumptions change the modeled maximum evacuation flow.

**Command:**
```bash
PYTHONPATH=src:experiments python experiments/capacity_sensitivity.py
```

**Inputs:** The committed Pacific Palisades road-network snapshot with 874 original nodes and 2,303 directed road edges. Both scenarios use the same augmented network of 876 nodes and 3,115 edges.

**Method:** The baseline retains the original estimated road capacities of 800 cars/hour per directional lane. The alternative scenario applies illustrative multipliers based on road classification: 1.00 for residential and unclassified roads, 1.25 for tertiary roads and links, 1.50 for secondary roads and links, 1.75 for primary roads, and 2.00 for trunk roads and links.

**Results:**

| Measurement | Baseline | Road-type scenario |
|---|---:|---:|
| Maximum flow (cars/hour) | 1,600 | 2,000 |
| Network nodes | 876 | 876 |
| Network edges | 3,115 | 3,115 |

The alternative scenario increased the capacities of 408 physical directed road edges, adding 190,400 cars/hour to the sum of individual road-edge capacities. Maximum flow increased by 400 cars/hour, or 25%.

**CSV File:** `results/capacity_sensitivity.csv`

**What it shows:** The modeled evacuation throughput is sensitive to the road-capacity assumptions. Increasing capacities on multiple roads does not produce an equivalent increase in overall maximum flow because network bottlenecks continue to restrict throughput.

**Caveats:** The road-type multipliers are illustrative sensitivity assumptions, not Highway Capacity Manual–calibrated values. The selected exit remains provisional, and the model does not capture real evacuation demand, intersection delays, queues, or changing wildfire conditions. These results should not be interpreted as validated evacuation capacity.

### Exit-Corridor Capacity Sensitivity Analysis (2026-12-01)

**Commit:** `24dc5d8`

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions were not recorded.

**Purpose:** Evaluate how alternative road-capacity assumptions affect the maximum evacuation flow through the selected Palisades Drive exit corridor.

**Method:** The experiment identified two consecutive directed road edges on Palisades Drive, both with a baseline modeled capacity of 1,600 vehicles/hour. Each edge was assigned an alternative capacity based on two estimated directional lanes and hypothetical per-lane capacities of 600, 800, 1,000, and 1,200 vehicles/hour. Both edges were modified together while all other road capacities remained unchanged.

**Command:**

`python experiments/exit_corridor_sensitivity.py`

**Results:**

| Assumed capacity per lane | Corridor edge capacity | Maximum flow |
|---|---|---|
| 600 vehicles/hour | 1,200 vehicles/hour | 1,200 vehicles/hour |
| 800 vehicles/hour | 1,600 vehicles/hour | 1,600 vehicles/hour |
| 1,000 vehicles/hour | 2,000 vehicles/hour | 2,000 vehicles/hour |
| 1,200 vehicles/hour | 2,400 vehicles/hour | 2,400 vehicles/hour |

**CSV File:** `results/exit_corridor_sensitivity.csv`

**Findings:** Across the four tested scenarios, maximum flow matched the assigned capacity of the two exit-corridor road edges. This demonstrates that modeled evacuation throughput is sensitive to the assumed capacities of the selected Palisades Drive corridor. It also helps explain why widening individual roads in E3 did not increase maximum flow: improving only one limiting segment may leave another bottleneck unchanged.

**Limitations:** The tested capacities are hypothetical sensitivity values, not observed traffic measurements or Highway Capacity Manual–calibrated estimates. The network uses one provisional evacuation exit and assumes idealized source connections. Traffic demand, signal timing, intersection operations, queues, travel times, and wildfire progression are not modeled in this corridor sensitivity experiment. The results should not be interpreted as validated real-world evacuation capacity.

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
