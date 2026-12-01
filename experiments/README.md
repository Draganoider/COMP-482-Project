# Experiments

One script per experiment, each run with **one command** from the repository root, each writing its
tables and plots to `results/`. This is a graded requirement (AGENTS.md hard rule 2). Owner: the
Experiments Lead.

| # | Layer | Question | Script | Status |
|---|---|---|---|---|
| E1 | 1 | Which max-flow algorithm is faster on our inputs, and does each stay within its bound? | `e1_max_flow.py` | Implemented — preliminary results |
| E2 | 1 | Which road closures cost the most capacity? | `e2_road_closures.py` | Implemented — preliminary results|
| E3 | 1 | Is the min cut a good guide to which road to widen, against brute force? | `e3_best_road_to_widen.py` | Implemented — preliminary results |
| E4 | 2 | How much does the fire cost, and how does the result relate to layer 1's rate × time? | `e4_fire_cost.py` | Later |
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

Residential roads are used to identify potential evacuation starting intersections. We identified 813 residential starting-node candidates, of which 811 could reach the selected candidate exit on Palisades Drive. These 811 reachable origins are connected to an artificial super-source, while the candidate exit is connected to an artificial super-sink. The augmented evacuation network contains 876 nodes and 3,115 edges. The exit is provisional and has not been verified as a safe evacuation destination.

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

For our wildfire evacuation model, we identify potential starting locations using residential roads in the Pacific Palisades network.

Intersections connected to residential roads are treated as possible evacuation starting nodes. This is a simplified approach because we do not have individual household or population data.

Our analysis identified 813 residential starting-node candidates.

For evacuation exits, we examined intersections near the boundary of our study area and compared them with a larger road network to identify roads extending outside the selected area.

Two potential boundary-crossing roads were identified:

La Mesa Drive

Palisades Drive

These roads were selected as preliminary exit candidates because they connect nodes inside the study network to nodes outside it.

We also checked whether the residential starting nodes could reach at least one candidate exit using directed road connections.

Although La Mesa Drive and Palisades Drive were both investigated as potential exits, the current E1–E3 experiments use the Palisades Drive candidate node (`14109380556`) as the single modeled exit. Of the 813 residential starting-node candidates, 811 can reach this selected exit. The exit remains provisional and has not been verified as an officially designated or safe wildfire evacuation route.

For the current network model, residential intersections represent potential evacuation origins, and the selected Palisades Drive node represents the modeled exit.

### Exit-node verification

Using the original downloaded `data/raw/palisades_roads.graphml` dataset, we identified two terminal-node candidates associated with the documented boundary roads:

| Road | Candidate node ID |
|---|---|
| La Mesa Drive | `271821708` |
| Palisades Drive | `14109380556` |

These candidates each have one neighboring intersection in the saved directed network.

Using these two nodes as candidate exits, a directed reachability check reproduced the reported result: 811 of 813 residential starting nodes could reach at least one candidate, while 2 could not.

These node IDs were reconstructed from the saved network and have not been confirmed as the exact exits selected during the original larger-network analysis. The La Mesa Drive candidate has no incoming road edges in the saved graph and therefore cannot serve as a reachable destination from other intersections.

The candidates are modeling assumptions, not officially designated or verified safe wildfire evacuation routes.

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

To regenerate the augmenting-path graph from existing benchmark results without rerunning E1:

```bash
python experiments/plot_e1_augmenting_paths.py
```

The operations graph compares measured edge scans against theoretical complexity expressions. For Ford-Fulkerson, scans are divided by `E × max_flow`, corresponding to its integer-capacity upper bound of O(E|f*|). For Edmonds-Karp, scans are divided by `V × E²`, corresponding to its O(VE²) upper bound. Here, V is the number of nodes and E is the number of edges. These ratios are comparisons against asymptotic bounds, not proofs of worst-case complexity. Because the algorithms use different denominators, their normalized values should not be directly compared to determine which algorithm performs fewer operations.

The synthetic experiments use six network sizes (30, 100, 300, 1,000, 2,000, and 3,000 nodes), three random seeds (42, 43, and 44), and three maximum-capacity settings (10, 100, and 1,000). An additional source-to-sink path is included to guarantee connectivity, with each added edge assigned the selected maximum capacity. Each algorithm is executed five times per configuration, producing 54 configurations and 540 individual algorithm executions. The experiments also record augmenting paths, edge scans, and normalized edge scans.

The Pacific Palisades experiment uses the fixed road-network snapshot at `data/palisades_roads_snapshot.graphml`, derived from the OpenStreetMap dataset in Issue #10.

In the expanded synthetic experiments, Edmonds-Karp was faster in 40 of the 54 configurations. Its advantage was more noticeable on larger networks: at 3,000 nodes, the median execution times across configurations were 91.3830 ms for Ford-Fulkerson and 17.6776 ms for Edmonds-Karp, approximately a 5.2-fold difference. On the augmented Pacific Palisades evacuation network, both algorithms returned a maximum flow of 1,600 cars/hour. Ford-Fulkerson had a median execution time of 1.0188 ms, compared with 1.4002 ms for Edmonds-Karp. The augmented network contains 876 nodes and 3,115 edges, including artificial super-source and super-sink connections.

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

The baseline maximum flow was 1,600 cars/hour. Closing either road edge 4154 or 4284 individually reduced the modeled maximum flow to zero, a loss of 1,600 cars/hour. Road 4284 belonged to the original minimum cut, while road 4154 did not belong to the particular minimum cut returned by the algorithm.

We also compared these roads with the original minimum cut. Some roads outside the minimum cut caused the same capacity loss as roads inside it.

These results use estimated road capacities and an augmented evacuation network connecting 811 reachable residential starting nodes to one provisional candidate exit through artificial super-terminal connections. The candidate exit has not been verified as a safe evacuation destination. Each physical directed edge was closed independently; simultaneous closures, actual traffic demand, congestion, travel times, and fire progression were not modeled. The results describe idealized network throughput rather than actual evacuation performance.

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

The augmented Pacific Palisades evacuation network had a baseline maximum flow of 1,600 cars/hour. None of the 2,303 individual directed-road widenings increased maximum flow. Widening minimum-cut road edge 4284 from 1,600 to 2,400 cars/hour also produced zero gain, indicating that increasing one road's capacity does not necessarily improve overall network throughput.

In the synthetic tests, widening a single bottleneck improved maximum flow by 800 cars per hour. However, widening one of two equal bottlenecks did not improve it.

These results show that widening a minimum-cut road does not always increase maximum flow. Other bottlenecks may still limit the network.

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
| Edges | 3,115 | 3,115 |
| Maximum flow (cars/hour) | 1,600 | 2,000 |

The alternative scenario increased the capacities of 408 physical directed road edges, adding 190,400 cars/hour across their individual capacity values. However, overall maximum flow increased by only 400 cars/hour (25%), illustrating how network bottlenecks constrain throughput.

These multipliers are illustrative sensitivity assumptions, not Highway Capacity Manual–calibrated estimates. Neither scenario accounts for actual evacuation demand, intersection delays, traffic queues, or wildfire conditions. The original committed road-network snapshot and E1–E3 baseline experiments remain unchanged.
