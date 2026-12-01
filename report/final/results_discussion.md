# Results and Discussion

## Dataset

We used road-network data from OpenStreetMap through OSMnx to study a 3 km area around Pacific Palisades, California. We preserved the processed road network in `data/palisades_roads_snapshot.graphml` so the experiments can be reproduced using the same network topology and estimated road capacities. The original network contained 874 nodes and 2,303 directed road edges. We estimated road capacity using 800 cars per hour per directional lane. Since 1,105 road edges did not include lane information, we used estimated lane counts for those roads.

We identified 813 possible starting nodes near residential roads. Of those, 811 could reach our selected candidate exit on Palisades Drive. We connected these residential starting nodes to an artificial super-source and the candidate exit to an artificial super-sink. The resulting evacuation network contained 876 nodes and 3,115 edges.

We used this same augmented evacuation network for E1, E2, and E3. The selected exit is a provisional modeling assumption, not a confirmed safe evacuation destination. Therefore, our maximum-flow results describe idealized road-network throughput rather than the number of residents who could safely evacuate.

## E1: Algorithm Performance

We compared Ford-Fulkerson and Edmonds-Karp using synthetic networks with 30, 100, 300, 1,000, 2,000, and 3,000 nodes, spanning two orders of magnitude. For each network size, we tested three random seeds (42, 43, and 44) and three maximum-capacity settings (10, 100, and 1,000). Each algorithm was run five times per configuration, giving us 54 configurations and 540 individual algorithm runs.

The table shows the median of the nine configuration-level median execution times for each network size.

| Network | Ford-Fulkerson (ms) | Edmonds-Karp (ms) |
|---|---:|---:|
| 30 nodes | 0.0514 | 0.0548 |
| 100 nodes | 0.2151 | 0.2623 |
| 300 nodes | 2.3536 | 1.0595 |
| 1,000 nodes | 21.9560 | 3.9637 |
| 2,000 nodes | 48.5850 | 8.6874 |
| 3,000 nodes | 91.3830 | 17.6776 |

Both algorithms returned identical maximum-flow values for each configuration. Edmonds-Karp was faster in 40 of the 54 configurations, with a stronger advantage on larger networks.

We also recorded normalized edge scans, calculated by dividing edges scanned by the number of network edges. At 3,000 nodes, Ford-Fulkerson had a median of 94.44 normalized edge scans, compared with 19.19 for Edmonds-Karp. This represents approximately 4.9 times fewer normalized edge scans for Edmonds-Karp. At this network size, Edmonds-Karp was also approximately 5.2 times faster based on the median execution times.

On the Pacific Palisades evacuation network, both algorithms calculated a maximum flow of 1,600 cars/hour. Ford-Fulkerson had a median execution time of 1.0188 ms, while Edmonds-Karp had a median of 1.4002 ms.

These results partly support H1. Edmonds-Karp generally performed better on larger synthetic networks, while Ford-Fulkerson remained competitive at smaller flow values and was slightly faster in the Pacific Palisades experiment.

We also compared measured edge scans against theoretical complexity bounds using a second log-log graph. For Ford-Fulkerson, we divided edge scans by `E × max_flow`, based on its O(E|f*|) upper bound for integer capacities. For Edmonds-Karp, we divided edge scans by `V × E²`, based on its O(VE²) upper bound.

Ford-Fulkerson's normalized ratio generally increased with network size, while Edmonds-Karp's ratio decreased. These measurements provide an empirical comparison with theoretical upper-bound expressions, not proof of worst-case complexity. Because the denominators differ, the ratios should not be compared directly to determine which algorithm performs fewer operations.

We also examined augmenting-path counts relative to the theoretical bounds. For Ford-Fulkerson, we divided the number of augmenting paths by the maximum flow (f*). For Edmonds-Karp, we divided the number of augmenting paths by V × E.

Ford-Fulkerson's median normalized augmentation count increased from 0.0500 at 30 nodes to 0.9221 at 3,000 nodes. Edmonds-Karp remained substantially below its theoretical O(VE) augmentation bound across the tested network sizes.

At 3,000 nodes, Ford-Fulkerson required between 10 and 2,091 augmentations across configurations with different maximum-flow values, while Edmonds-Karp required between 7 and 20. These results provide empirical evidence consistent with Ford-Fulkerson's flow-dependent complexity. However, differences in network topology, seeds, and capacity distributions may also influence the results. The experiments support H1 for the tested inputs but do not prove general theoretical complexity bounds.

**Figure 1:** `results/e1/e1_max_flow.png` — Execution-time comparison.

**Figure 2:** `results/e1/e1_operations.png` — Edge scans normalized against theoretical complexity bounds.

**Additional E1 figure:** `results/e1/e1_augmenting_paths.png` — Augmenting paths normalized against theoretical bounds.

## E2: Road Closure Analysis

We tested closing each of the 2,303 physical directed road edges individually in the augmented Pacific Palisades evacuation network. For each closure, we set the road's capacity to zero and recalculated maximum flow using Edmonds-Karp. Artificial super-source and super-sink connections were excluded from the closure tests.

The baseline maximum flow was 1,600 cars/hour, matching the minimum-cut capacity. The original minimum cut contained one directed road edge.

Two roads caused the largest reduction in maximum flow:

| Road Edge ID | Capacity Lost (cars/hour) | In Original Minimum Cut? |
|---|---:|---|
| 4154 | 1600 | No |
| 4284 | 1600 | Yes |

Closing either road individually reduced the modeled maximum flow from 1,600 cars/hour to zero. The remaining 2,301 directed road edges produced zero capacity loss when closed individually.

These results partly support H2. Road 4284 was part of the original minimum cut, but road 4154 was not part of that particular minimum cut and still caused the same capacity loss. This shows that examining only one original minimum cut is not enough to identify every road whose closure could reduce evacuation throughput.

**Figure 3:** `results/e2/e2_top_closures.png`

## E3: Road Widening Analysis

We tested increasing the capacity of each of the 2,303 physical directed road edges individually by 800 cars/hour in the augmented Pacific Palisades evacuation network. The artificial super-source and super-sink connections were excluded from widening tests.

The baseline maximum flow was 1,600 cars/hour. None of the 2,303 individual road widenings increased this maximum flow.

Road edge 4284 belonged to the original minimum cut. Increasing its capacity from 1,600 to 2,400 cars/hour did not improve the network's maximum flow, which remained at 1,600 cars/hour.

To better understand this result, we also tested smaller synthetic networks.

| Network | Baseline Maximum Flow | Best Widening Gain |
|---|---:|---:|
| Pacific Palisades evacuation network | 1600 | 0 |
| Equal bottlenecks | 100 | 0 |
| Single bottleneck | 100 | 800 |

In the equal-bottleneck network, widening one road did not improve maximum flow because another bottleneck continued to limit capacity. In the single-bottleneck network, widening the limiting road increased maximum flow from 100 to 900.

These results support H3 by demonstrating that widening a road in the original minimum cut does not guarantee an increase in overall network throughput. Other bottlenecks can continue to limit flow even after one road's capacity is increased.

**Figure 4:** `results/e3/e3_widening_comparison.png`

## Road-Capacity Sensitivity Analysis

We also evaluated how alternative road-capacity assumptions affect the Pacific Palisades evacuation model. The original baseline used estimated capacities of 800 cars/hour per directional lane. In a separate sensitivity scenario, we applied illustrative multipliers based on road classification, ranging from 1.00 for residential roads to 2.00 for trunk roads.

| Measurement | Baseline | Road-type scenario |
|---|---:|---:|
| Maximum flow (cars/hour) | 1,600 | 2,000 |
| Nodes | 876 | 876 |
| Edges | 3,115 | 3,115 |

The alternative scenario increased the capacities of 408 directed road edges, adding 190,400 cars/hour across individual edge capacities. However, maximum flow increased by only 400 cars/hour (25%). This demonstrates that modeled evacuation throughput is sensitive to road-capacity assumptions while remaining constrained by network bottlenecks.

The road-type multipliers are illustrative sensitivity parameters rather than Highway Capacity Manual–calibrated capacities. The analysis does not establish actual evacuation throughput or safety.

## Strengths and Limitations

One strength of our experiments is that we tested the algorithms on both synthetic networks and real geographic road-network data. Our expanded synthetic benchmarks used six network sizes spanning two orders of magnitude, three random seeds, and three capacity settings, which allowed us to compare performance under different conditions. We also tested all 2,303 physical directed roads individually for closures and widening.

Another strength is that E1, E2, and E3 used the same augmented evacuation network. Instead of selecting only one road intersection as the source, we connected 811 reachable residential starting nodes to an artificial super-source and one provisional candidate exit to a super-sink.

However, our model has several limitations. Road capacities were estimated rather than measured, with 1,105 road edges missing lane information and 74 containing ambiguous list-valued lane counts. We used a simplified capacity assumption of 800 cars/hour per directional lane rather than a road-type-specific traffic-capacity model.

Our selected exit on Palisades Drive has not been independently verified as a safe evacuation destination. The artificial super-source connections allow flow from residential intersections without modeling actual household demand or vehicle availability.

The original E1, E2, and E3 experiments do not explicitly model traffic-signal operations, intersection delays, travel times, traffic queues, shelter capacity, or changing wildfire conditions. A separate exploratory HCM-informed scenario introduces simplified capacity constraints at identified signalized intersections, but it does not reproduce actual signal timing, turning movements, or intersection delays. Closing one directed road edge is not necessarily equivalent to closing an entire physical street, and we did not evaluate simultaneous road closures or combinations of road widenings.

Therefore, the maximum flow of 1,600 cars/hour represents idealized throughput under our network assumptions, not the number of people who could safely evacuate during a real wildfire.

Overall, our experiments showed that Edmonds-Karp generally performed better on larger synthetic networks, while Ford-Fulkerson remained competitive on smaller networks and our Pacific Palisades model. Road closures outside one original minimum cut could still eliminate modeled flow, and widening a single road did not necessarily increase maximum-flow capacity.

### Road-Capacity and Exit-Corridor Sensitivity

The Pacific Palisades evacuation model uses estimated roadway capacities based on directional lane counts. The original baseline assumes 800 vehicles per hour per directional lane. These estimates are planning assumptions rather than measured traffic capacities.

The baseline model produced a maximum flow of 1,600 vehicles per hour. Minimum-cut analysis identified a directed segment of Palisades Drive as a limiting connection. A second consecutive segment was also fully utilized, with both segments carrying 1,600 modeled vehicles per hour.

To evaluate the influence of roadway-capacity assumptions, we performed a sensitivity experiment in which both Palisades Drive segments were adjusted simultaneously. We tested hypothetical capacities of 600, 800, 1,000, and 1,200 vehicles per hour per directional lane. The resulting maximum flows were 1,200, 1,600, 2,000, and 2,400 vehicles per hour, respectively.

These results demonstrate that the modeled evacuation throughput depends strongly on the capacity assumptions assigned to the selected exit corridor. They also help explain why independently widening individual roads in E3 did not improve maximum flow: increasing one limiting segment may leave another consecutive segment unchanged.

We additionally implemented an exploratory signalized-intersection scenario using node splitting and assumed capacity constraints. The scenario retained a maximum flow of 1,600 vehicles per hour, with the same Palisades Drive segment forming a minimum cut. This indicates that the provisional signal constraints did not reduce maximum throughput below the baseline in the tested network.

The capacity methodology was informed by Federal Highway Administration guidance on planning-level roadway capacity and signalized-intersection operations. However, the alternative per-lane capacities and signal assumptions are illustrative, not values directly calibrated from the Highway Capacity Manual. The OpenStreetMap dataset lacks complete directional lane information, signal timing, intersection lane groups, and observed traffic volumes.

Consequently, these results should be interpreted as sensitivity analyses of an idealized network with one provisional evacuation exit, not as validated real-world evacuation forecasts.