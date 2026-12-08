# Experiments

One script per experiment, each run with **one command** from the repository root, each writing its
tables and plots to `results/`. This is a graded requirement (AGENTS.md hard rule 2). Owner: the
Experiments Lead.

| # | Layer | Question | Script | Status |
|---|---|---|---|---|
| E1 | 1 | Which max-flow algorithm is faster on our inputs, and does each stay within its bound? | `e1_max_flow.py` | Implemented — preliminary results |
| E2 | 1 | Which road closures cost the most capacity? | `e2_road_closures.py` | Implemented — preliminary results|
| E3 | 1 | Is the min cut a good guide to which road to widen, against brute force? | `e3_best_road_to_widen.py` | Implemented — preliminary results |
| E4 | 2 | How much does the fire cost, and how does the result relate to layer 1's rate × time? | `e4_fire_cost.py` | Implemented — results in findings.md (layer 2 stretch goal) |
| E5 | 2 | How much better is the max-flow plan than everyone taking their shortest route? | `e5_shortest_routes.py` | Later |

The hypotheses behind each are in [findings.md](../docs/llm-wiki/findings.md#hypotheses-to-test).

## Each experiment

- **Runs as** `python experiments/<script>.py`, with no arguments needed, and is listed in the
  README's *Running the experiments* table in the same pull request.
- **Writes** `results/<e-number>/` only: a CSV with one row per (algorithm, input, size, seed,
  repetition), and the plots, made from that CSV by the same script.
- **Fixes its seeds** and generates inputs outside the timed region.
- **Follows** [benchmarking.md](../docs/llm-wiki/benchmarking.md): repetitions, medians, sizes
  that span orders of magnitude, operation counts as well as time.
- **Is recorded** in [findings.md](../docs/llm-wiki/findings.md) the day it's run, with the
  machine, commit and conditions.

## Pacific Palisades Road Network

We use OpenStreetMap road data downloaded through OSMnx for a study area centered near Pacific Palisades, California. The initial network contains 874 nodes and 2,303 directed road edges. Each edge has an estimated capacity in cars per hour, based on lane information and provisional assumptions.

Some roads do not include lane information, so estimated default lane counts are used. The assumptions and limitations are explained in the Road Capacity Assumptions section below.

Residential roads are used to identify potential evacuation starting intersections. The updated model connects 785 reachable residential origins to an artificial super-source and 33 boundary exit nodes to an artificial super-sink. Residential nodes designated as exits are excluded from the starting-node set. The augmented evacuation network contains 876 nodes and 3,121 edges, including 2,303 physical directed road edges and 818 artificial terminal connections. The exits represent modeled boundary destinations, not verified safe evacuation routes or officially designated shelters.

The road data has been converted into the project's FlowNetwork format, preserving all 874 nodes, 2,303 directed edges, and their individual modeled capacities.

A small sample containing 30 nodes and 55 directed edges is saved in data/palisades_sample.graphml. This sample is weakly connected and all its edges have positive capacities.

### Reproducing the road-network experiments

E1–E3 use a fixed Pacific Palisades road-network snapshot stored at `data/palisades_roads_snapshot.graphml`. This file contains 874 nodes and 2,303 directed road edges with estimated capacities. The snapshot is committed to the repository so experiments use the same network across machines.

The original road data was downloaded from OpenStreetMap using OSMnx and processed by `experiments/fetch_roads.py`. To generate a fresh dataset, run:

```bash
python experiments/fetch_roads.py
```

This saves the downloaded and processed network to `data/raw/palisades_roads.graphml`. The `data/raw/` directory is excluded from Git.

To reproduce the experiments using the committed snapshot, run the following commands from the repository root:

```bash
python experiments/e1_max_flow.py
python experiments/e2_road_closures.py
python experiments/e3_best_road_to_widen.py
```

Each experiment writes its CSV results and figures to the corresponding directory under `results/`.

**Reproducibility note:** The snapshot fixes the road-network topology and estimated capacities, but execution times may vary between machines. A fresh OpenStreetMap download may produce different road data and will not automatically replace the committed snapshot.

## Maximum-Flow Validation

We validated the 30-node Pacific Palisades sample using NetworkX and our team's Edmonds-Karp implementation.

Both algorithms produced a maximum flow of 1,600 cars per hour using the same source, sink, directed edges, and estimated road capacities.

The team's Edmonds-Karp algorithm found 1 augmenting path and scanned 117 edges.

This test confirms that both implementations agree on the selected sample network. Additional testing is needed to evaluate other source-sink pairs and larger networks.

To reproduce the validation, run:
```bash
python experiments/validate_sample.py
```

### Full-network validation

The updated 33-exit evacuation network was independently
validated using NetworkX. Parallel directed edges were combined
by summing their capacities in the NetworkX reference graph.

| Capacity scenario | Ford-Fulkerson | Edmonds-Karp | NetworkX |
|---|---:|---:|---:|
| Baseline | 45,600 | 45,600 | 45,600 |
| Road-type | 50,800 | 50,800 | 50,800 |
| HCM-informed | 44,300 | 44,300 | 44,300 |

All maximum-flow values are expressed in cars/hour.

All three implementations agreed under each capacity scenario.
The HCM-informed scenario introduces illustrative capacity
constraints at signalized intersections, including signalized
exit nodes.

Eight additional regression tests were added to verify boundary
crossing detection, multiple-exit network construction,
signalized exit handling, and the committed road snapshot.
All 280 automated tests passed.

This validation confirms mathematical agreement between the
implementations for the constructed network. It does not
establish that the estimated capacities accurately predict
real-world evacuation throughput.

### Road Capacity Assumptions

The Pacific Palisades experiments use an estimated capacity of 800 cars/hour per directional lane. This is a simplified modeling parameter, not a measured traffic-flow rate or a verified evacuation capacity.

Road capacities are estimated from OpenStreetMap lane and one-way attributes:

- For one-way roads, the model assigns the available lane count to the directed road.
- For two-way roads, the model estimates directional lanes by dividing the total lane count by two, using a minimum of one lane.
- When lane information is missing or cannot be interpreted, the model assumes two total lanes for a two-way road or one lane for a one-way road.
- The model does not separately handle turn lanes, reversible lanes, intersection delays, or ambiguous lane-count values.

Of the 2,303 directed road edges in the downloaded dataset, 1,105 were missing lane information and 74 had list-valued lane information that the current parser treats as ambiguous. These edges use the default lane assumptions described above.

These assumptions introduce uncertainty into the calculated maximum flow. The results should be interpreted as comparisons within the simplified network model rather than predictions of actual vehicle evacuation rates. Future improvements could include more detailed lane-direction data and sensitivity tests using different capacity assumptions.

## Evacuation Starting Nodes and Exit Selection

Intersections connected to residential roads represent potential
evacuation origins. This is a simplified approach because individual
household and population data are unavailable.

The evacuation model connects 785 reachable residential origins
to 33 boundary exit nodes. Exit nodes are excluded from the
residential starting-node set.

### Boundary-crossing selection method

The original road network was downloaded using OSMnx with a
3,000-meter distance around the center (34.0481, -118.5269).
A larger network was downloaded using a 3,500-meter distance
around the same center.

The original study-area bounding box is approximately:

| Boundary | Coordinate |
|---|---:|
| North | 34.075080 |
| South | 34.021120 |
| East | -118.494338 |
| West | -118.559462 |

The boundary-crossing function in `fetch_roads.py` identifies exits
using the following criteria:

1. The candidate node exists in both road networks.
2. The candidate has at least one incoming directed road edge
   in the original network.
3. The larger network contains an outgoing connection from
   the candidate to a node absent from the original network.
4. The destination node is geographically outside the original
   bounding box.
5. Multiple outbound connections from the same candidate are
   represented by one exit node.

This method identified 47 outbound node-to-node connections
across 33 distinct exit nodes.

### Verified evacuation exit nodes

| OSM node ID | Outbound road or roads |
|---|---|
| 122569528 | Tramonto Drive |
| 122569559 | Los Liones Drive |
| 122610494 | 19th Street |
| 122614797 | 15th Street |
| 122685798 | 22nd Street, Georgina Avenue |
| 122685848 | 21st Street |
| 122685849 | 21st Place |
| 122767028 | 3rd Street |
| 122767050 | 12th Street |
| 122773778 | Montana Avenue, 14th Street |
| 122773809 | Ocean Avenue |
| 122785644 | 24th Street |
| 122790227 | 4th Street, Washington Avenue |
| 122790243 | 10th Street |
| 122790246 | Washington Avenue, 11th Street |
| 122857915 | Allenford Avenue, 26th Street |
| 122919066 | California Avenue, 5th Street |
| 122919070 | 6th Street |
| 122919077 | California Avenue, 9th Street |
| 122925012 | Lincoln Boulevard, Wilshire Boulevard |
| 122990191 | Alta Avenue, 16th Street |
| 123082461 | West Sunset Boulevard |
| 123138338 | 7th Street, Wilshire Boulevard |
| 123224920 | Carlyle Avenue, 20th Street |
| 123257603 | 17th Street |
| 123257609 | Marguerita Avenue, 18th Street |
| 536314583 | 23rd Street, West San Vicente Boulevard |
| 6031886275 | Pacific Coast Highway |
| 9416815557 | Pacific Coast Highway, Palisades Beach Road |
| 10076396238 | Idaho Avenue, 2nd Street |
| 12489336559 | Unnamed road |
| 13593901464 | Euclid Street, Idaho Avenue |
| 14109380556 | Palisades Drive |

All 33 exit nodes are included in `CANDIDATE_EXITS` in
`evacuation_network.py`. The boundary-crossing verification
reproduced the configured exit set without missing or
unexpected nodes.

### Excluded candidates

La Mesa Drive (node 271821708) was excluded because it has
no incoming directed road edges in the original network.

An additional 13 geographically internal nodes in the larger
simplified network were absent from the original snapshot.
They had no direct connections to shared nodes or directed
reachability from snapshot nodes within the larger network's
induced internal subgraph. They were therefore excluded from
the retained evacuation model.

### Limitations

The study area is approximately six kilometers across and
extends into parts of Santa Monica, including residential
streets near Montana Avenue, Lincoln Boulevard, and Wilshire
Boulevard. Residential origins therefore represent the full
downloaded study area, not exclusively Pacific Palisades.

The exit-selection method depends on the retained OpenStreetMap
topology and OSMnx graph simplification. It does not guarantee
that every physical boundary-crossing road has been identified.

The baseline model uses nonbinding artificial connections
between the selected exit nodes and the super-sink. It does
not directly impose the capacities of roads continuing
outside the study area.

These exit nodes represent modeled boundary destinations,
not officially designated shelters or verified safe wildfire
evacuation routes.

## E1: Ford-Fulkerson vs Edmonds-Karp

For this experiment, we compared Ford-Fulkerson and Edmonds-Karp to see how their running times change with different network sizes.

We tested random networks with 30, 100, 300, 1,000, 2,000, and 3,000 nodes, spanning two orders of magnitude, using three random seeds and three capacity settings.

Each algorithm was tested five times on each network. We recorded the running times, maximum flow, augmenting paths, and edges scanned.

To run the experiment from the repository root:

```bash
python experiments/e1_max_flow.py
```

This command runs both algorithms, saves the CSV results, and generates two graphs: one comparing execution times and another comparing edge scans normalized against theoretical complexity bounds.

The files are saved in `results/e1/`:

- `e1_max_flow.csv` — Synthetic-network median results.
- `e1_max_flow_runs.csv` — Individual synthetic-network measurements.
- `e1_palisades.csv` — Pacific Palisades median results.
- `e1_palisades_runs.csv` — Individual road-network measurements.
- `e1_max_flow.png` — Log-log performance graph.
- `e1_operations.png` — Log-log graph of edge scans normalized against theoretical complexity expressions.

- `e1_augmenting_paths.png` — Log-log graph of augmenting paths normalized by maximum flow for Ford-Fulkerson and V × E for Edmonds-Karp.

`plot_e1.py`, `plot_e2.py` and `plot_e3.py` redraw their plots from the committed CSVs and also write an SVG copy, which the report uses because it stays sharp at any zoom. For E4, `python experiments/e4_fire_cost.py --plot-only` redraws `e4_cars_out.png` and `.svg` from `e4_fire_cost.csv` without rerunning the experiment.

To regenerate the augmenting-path graph from existing benchmark results without rerunning E1:

```bash
python experiments/plot_e1_augmenting_paths.py
```

The operations graph compares measured edge scans against theoretical complexity expressions. For Ford-Fulkerson, scans are divided by `E × max_flow`, corresponding to its integer-capacity upper bound of O(E|f*|). For Edmonds-Karp, scans are divided by `V × E²`, corresponding to its O(VE²) upper bound. Here, V is the number of nodes and E is the number of edges. These ratios are comparisons against asymptotic bounds, not proofs of worst-case complexity. Because the algorithms use different denominators, their normalized values should not be directly compared to determine which algorithm performs fewer operations.

The synthetic experiments use six network sizes (30, 100, 300, 1,000, 2,000, and 3,000 nodes), three random seeds (42, 43, and 44), and three maximum-capacity settings (10, 100, and 1,000). An additional source-to-sink path is included to guarantee connectivity, with each added edge assigned the selected maximum capacity. Each algorithm is executed five times per configuration, producing 54 configurations and 540 individual algorithm executions. The experiments also record augmenting paths, edge scans, and normalized edge scans.

The Pacific Palisades experiment uses the fixed road-network snapshot at `data/palisades_roads_snapshot.graphml`, derived from the OpenStreetMap dataset in Issue #10.

In the expanded synthetic experiments, Edmonds-Karp was faster in 40 of the 54 configurations. Its advantage was more noticeable on larger networks: at 3,000 nodes, the median execution times across configurations were 93.2655 ms for Ford-Fulkerson and 17.4741 ms for Edmonds-Karp, approximately a 5.34-fold difference. On the updated Pacific Palisades evacuation network with 33 exits, both algorithms returned a maximum flow of 45,600 cars/hour. Ford-Fulkerson had a median execution time of 17.5581 ms, compared with 27.8347 ms for Edmonds-Karp. Both algorithms used 55 augmenting paths. In the first measured run, Ford-Fulkerson scanned 193,480 edges and Edmonds-Karp scanned 330,769 edges. The augmented network contains 876 nodes and 3,121 edges, including artificial super-source and super-sink connections. These measurements describe performance on the tested inputs and do not establish worst-case time complexity.

## E2: Road Closure Analysis

For this experiment, we wanted to see which roads would cause the biggest decrease in evacuation capacity if they were closed.

We used the Pacific Palisades road network with 874 nodes and 2,303 directed edges. We calculated the original maximum flow, then closed each road individually and calculated the new maximum flow.

To run the experiment from the project folder:

```bash
python experiments/e2_road_closures.py
```

The program automatically saves two files in `results/e2/`:

- `e2_road_closures.csv` — Results for all 2,303 road closures.
- `e2_top_closures.png` — Graph showing the 10 closures with the greatest capacity loss.

The updated baseline maximum flow was 45,600 cars/hour.
Of the 2,303 individual directed-road closures tested, 56 reduced
maximum flow and 2,247 produced no capacity loss.

The selected minimum cut contained 55 directed road edges, all of
which reduced maximum flow when closed individually. Road edges
3870, 4154, and 4284 produced the largest capacity loss of 1,600
cars/hour, reducing maximum flow to 44,000 cars/hour.

The largest individual closure loss was approximately 3.51% of
the baseline maximum flow. No individual directed-road closure
reduced maximum flow to zero.

Road 4154 was outside the selected minimum cut but caused the
same capacity loss as road 4284, which belonged to that cut.
Additional NetworkX verification confirmed that both roads belong
to minimum cuts of capacity 45,600. These roads are consecutive
Palisades Drive segments with capacities of 1,600 cars/hour each.

These results partly support H2. All roads in the selected minimum
cut reduced maximum flow when closed. However, the only damaging
closure outside the selected cut belonged to an alternative minimum
cut. No damaging closure outside every minimum cut was demonstrated.

The augmented evacuation network connects 785 reachable residential
origins to 33 modeled boundary exits. Each physical directed edge
was closed independently. Simultaneous closures, actual traffic
demand, congestion, travel times, and fire progression were not
modeled. The results describe idealized network throughput rather
than actual evacuation performance.

## E3: Best Road to Widen

For this experiment, we wanted to find which road would improve evacuation capacity the most if we added one lane.

We tested the Pacific Palisades road network with 874 nodes and 2,303 directed edges. Each road was widened individually by adding 800 cars per hour to its capacity.

We also compared the results with the original minimum cut to see if minimum-cut roads were the best ones to widen.

To run the experiment from the project folder:

```bash
python experiments/e3_best_road_to_widen.py
```

The program saves three files in `results/e3/`:

- `e3_widening_gains.csv` — Results for all 2,303 directed roads.
- `e3_synthetic.csv` — Results from two small test networks.
- `e3_widening_comparison.png` — Graph comparing the synthetic networks.

The updated evacuation network had a baseline maximum flow
of 45,600 cars/hour. Of the 2,303 individual directed-road
widenings tested, 54 increased maximum flow and 2,249 produced
no improvement.

All 54 beneficial road widenings increased maximum flow by
800 cars/hour, resulting in a maximum flow of 46,400 cars/hour.
All 54 belonged to the selected minimum cut.

However, the selected minimum cut contained 55 directed road
edges. Widening road 4284 from 1,600 to 2,400 cars/hour produced
zero improvement because road 4154 remained a limiting
bottleneck along the same Palisades Drive corridor.

Additional NetworkX verification confirmed that roads 4154
and 4284 belong to minimum cuts of equal capacity, demonstrating
the existence of multiple minimum cuts.

In the synthetic tests, widening a single bottleneck improved
maximum flow by 800 cars/hour. However, widening one of two
equal bottlenecks did not improve maximum flow.

These results support H3. Minimum-cut membership is a useful
guide for identifying widening candidates, but it does not
guarantee an increase in maximum flow. Brute-force evaluation
reveals whether alternative minimum cuts prevent improvement.

The widening results represent hypothetical capacity changes
within the simplified network model, not recommendations
based on engineering feasibility or actual traffic conditions.

## Road-Capacity Sensitivity Analysis

We compared the original road-capacity model with an illustrative road-type capacity scenario to evaluate how capacity assumptions affect maximum evacuation flow.

The baseline uses the existing estimated capacities of 800 cars/hour per directional lane. The alternative scenario applies the following multipliers to those baseline capacities:

| Road classification | Capacity multiplier |
|---|---:|
| Residential, unclassified | 1.00 |
| Tertiary, tertiary link | 1.25 |
| Secondary, secondary link | 1.50 |
| Primary | 1.75 |
| Trunk, trunk link | 2.00 |

To reproduce the experiment from the repository root:

```bash
PYTHONPATH=src:experiments python experiments/capacity_sensitivity.py
```

The script saves its results to `results/capacity_sensitivity.csv`.

| Measurement | Baseline | Road-type scenario |
|---|---:|---:|
| Nodes | 876 | 876 |
| Edges | 3,121 | 3,121 |
| Maximum flow (cars/hour) | 45,600 | 50,800 |

The alternative scenario increased the capacities of 408 physical
directed road edges, adding 190,400 cars/hour across their individual
capacity values. Overall maximum flow increased by 5,200 cars/hour
(11.40%), illustrating how network bottlenecks constrain throughput.

These multipliers are illustrative sensitivity assumptions, not
Highway Capacity Manual-calibrated estimates. Neither scenario
accounts for actual evacuation demand, traffic queues, or wildfire
conditions.

### Palisades Drive corridor sensitivity

To evaluate the effect of changing capacity along the Palisades
Drive exit corridor, we modified the capacities of two consecutive
directed road segments while retaining the other baseline capacities.

To reproduce this experiment, run:

    python experiments/exit_corridor_sensitivity.py

| Capacity per directional lane | Corridor edge capacity | Maximum flow |
|---:|---:|---:|
| 600 | 1,200 | 45,200 |
| 800 | 1,600 | 45,600 |
| 1,000 | 2,000 | 46,000 |
| 1,200 | 2,400 | 46,400 |

Results are saved to results/exit_corridor_sensitivity.csv.

Doubling the modeled corridor capacity from 1,200 to 2,400
cars/hour increased overall maximum flow by approximately 2.65%.
Unlike the previous single-exit model, the updated network
does not depend exclusively on the Palisades Drive corridor.

The original committed road-network snapshot remains unchanged.
E1-E3 and both existing sensitivity experiments were rerun using
the updated 33-exit evacuation model.

### HCM-informed intersection sensitivity

The HCM-informed scenario introduces illustrative capacity
constraints at signalized intersections. Each signalized
intersection uses one assumed directional lane, a saturation
flow of 1,900 cars/hour/lane, and a green-time ratio of 0.5,
resulting in a modeled intersection capacity of 950 cars/hour.

The resulting maximum flow was 44,300 cars/hour, approximately
2.85% below the unrestricted baseline of 45,600 cars/hour.

These assumptions are illustrative and are not calibrated
against measured intersection traffic or signal timing data.

### Outbound boundary-capacity sensitivity

The baseline model uses unrestricted artificial connections
between the 33 boundary exit nodes and the super-sink.

To investigate this assumption, we preserved 47 directed
outbound road connections in:

`data/palisades_exit_connections.csv`

This dataset records exit nodes, outside destination nodes,
road names, lane attributes, coordinates, and estimated
outbound capacities.

The sensitivity experiment aggregates outbound road capacities
at each exit and introduces a capacity-limited connection
to an artificial outside node before adding the super-sink.

To reproduce this experiment offline, run:

    python experiments/outbound_capacity_sensitivity.py

| Measurement | Result |
|---|---:|
| Boundary exit nodes | 33 |
| Directed outbound connections | 47 |
| Combined estimated outbound capacity | 40,800 |
| Unrestricted baseline maximum flow | 45,600 |
| Constrained maximum flow | 36,800 |
| Capacity reduction | 8,800 |
| Percentage reduction | 19.30% |

Results are saved to `results/outbound_capacity_sensitivity.csv`.

Ford-Fulkerson, Edmonds-Karp, and NetworkX independently
returned the same constrained maximum flow of 36,800 cars/hour.

The results demonstrate the sensitivity of modeled evacuation
throughput to boundary discharge assumptions. The constrained
scenario is an additional experiment and does not replace
the E1-E3 baseline results or modify the original snapshot.

The estimated outbound capacities are based on the same
provisional lane-capacity assumptions as the baseline.
They do not represent measured evacuation rates, downstream
congestion, or verified safe evacuation destinations.

### Reproducing Capacity Scenario Results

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
