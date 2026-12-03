# Results and Discussion

## Dataset

We used road-network data from OpenStreetMap through OSMnx
to study an area around Pacific Palisades, California.
We preserved the processed road network in
`data/palisades_roads_snapshot.graphml` so the experiments
can be reproduced using the same network topology and
estimated road capacities.

The original network contained 874 nodes and 2,303 directed
road edges. We estimated road capacity using 800 cars per
hour per directional lane. Since 1,105 road edges did not
include lane information, we used estimated lane counts
for those roads.

To identify evacuation exits, we compared the original
road network with a larger surrounding network. This
analysis identified 47 outbound connections across 33
distinct boundary exit nodes.

These exits include connections along Palisades Drive,
Pacific Coast Highway, West Sunset Boulevard, West San
Vicente Boulevard, Wilshire Boulevard, and smaller
residential streets.

We connected 785 reachable residential starting nodes
to an artificial super-source and all 33 boundary exit
nodes to an artificial super-sink. The resulting
evacuation network contained 876 nodes and 3,121 edges.

We used this same augmented evacuation network for E1,
E2, and E3. All three experiments use the original
committed road-network snapshot.

The downloaded study area is approximately six kilometers
across and includes parts of Santa Monica. Therefore,
the residential starting nodes do not exclusively
represent Pacific Palisades residents.

The selected exits represent modeled boundary destinations,
not confirmed safe evacuation routes or officially
designated shelters. The baseline also assumes unrestricted
discharge at these boundary nodes.

Our maximum-flow results describe idealized road-network
throughput rather than the number of residents who could
safely evacuate during an actual wildfire.

## E1: Algorithm Performance

We compared Ford-Fulkerson and Edmonds-Karp using synthetic networks with 30, 100, 300, 1,000, 2,000, and 3,000 nodes, spanning two orders of magnitude. For each network size, we tested three random seeds (42, 43, and 44) and three maximum-capacity settings (10, 100, and 1,000). Each algorithm was run five times per configuration, giving us 54 configurations and 540 individual algorithm runs.

The table shows the median of the nine configuration-level median execution times for each network size.

| Network | Ford-Fulkerson (ms) | Edmonds-Karp (ms) |
|---|---:|---:|
| 30 nodes | 0.0522 | 0.0572 |
| 100 nodes | 0.2290 | 0.2826 |
| 300 nodes | 2.5800 | 1.1940 |
| 1,000 nodes | 23.1382 | 4.3567 |
| 2,000 nodes | 48.0163 | 9.3396 |
| 3,000 nodes | 93.2655 | 17.4741 |

Both algorithms returned identical maximum-flow values for each configuration. Edmonds-Karp was faster in 40 of the 54 configurations, with a stronger advantage on larger networks.

We also recorded normalized edge scans, calculated by dividing edges scanned by the number of network edges. At 3,000 nodes, Ford-Fulkerson had a median of 94.44 normalized edge scans, compared with 19.19 for Edmonds-Karp. This represents approximately 4.9 times fewer normalized edge scans for Edmonds-Karp. At this network size, Edmonds-Karp was also approximately 5.34 times faster based on the median execution times.

On the updated Pacific Palisades evacuation network,
both algorithms calculated a maximum flow of 45,600
cars/hour. NetworkX independently confirmed this result.

| Algorithm | Median runtime | Augmenting paths | Edges scanned (first run) |
|---|---:|---:|---:|
| Ford-Fulkerson | 17.5581 ms | 55 | 193,480 |
| Edmonds-Karp | 27.8347 ms | 55 | 330,769 |

Ford-Fulkerson was approximately 1.59 times faster than
Edmonds-Karp on this particular road-network benchmark.

These results partly support H1. Edmonds-Karp generally
performed better on larger synthetic networks, while
Ford-Fulkerson remained competitive at smaller flow values
and performed better on the tested Pacific Palisades network.

These measurements describe performance on the tested
inputs rather than general worst-case algorithm performance.

We also compared measured edge scans against theoretical complexity bounds using a second log-log graph. For Ford-Fulkerson, we divided edge scans by `E × max_flow`, based on its O(E|f*|) upper bound for integer capacities. For Edmonds-Karp, we divided edge scans by `V × E²`, based on its O(VE²) upper bound.

Ford-Fulkerson's normalized ratio generally increased with network size, while Edmonds-Karp's ratio decreased. These measurements provide an empirical comparison with theoretical upper-bound expressions, not proof of worst-case complexity. Because the denominators differ, the ratios should not be compared directly to determine which algorithm performs fewer operations.

We also examined augmenting-path counts relative to the theoretical bounds. For Ford-Fulkerson, we divided the number of augmenting paths by the maximum flow (f*). For Edmonds-Karp, we divided the number of augmenting paths by V × E.

Ford-Fulkerson's median normalized augmentation count increased from 0.0500 at 30 nodes to 0.9221 at 3,000 nodes. Edmonds-Karp remained substantially below its theoretical O(VE) augmentation bound across the tested network sizes.

At 3,000 nodes, Ford-Fulkerson required between 10 and 2,091 augmentations across configurations with different maximum-flow values, while Edmonds-Karp required between 7 and 20. These results provide empirical evidence consistent with Ford-Fulkerson's flow-dependent complexity. However, differences in network topology, seeds, and capacity distributions may also influence the results. The experiments support H1 for the tested inputs but do not prove general theoretical complexity bounds.

**Figure 1:** `results/e1/e1_max_flow.png` — Execution-time comparison.

**Figure 2:** `results/e1/e1_operations.png` — Edge scans normalized against theoretical complexity bounds.

**Additional E1 figure:** `results/e1/e1_augmenting_paths.png` — Augmenting paths normalized against theoretical bounds.

## E2: Road Closure Analysis

We tested closing each of the 2,303 physical directed
road edges individually in the augmented Pacific Palisades
evacuation network. For each closure, we set the road's
capacity to zero and recalculated maximum flow using
Edmonds-Karp. Artificial super-source and super-sink
connections were excluded from the closure tests.

The baseline maximum flow was 45,600 cars/hour,
matching the minimum-cut capacity. The selected minimum
cut contained 55 directed road edges.

| Measurement | Result |
|---|---:|
| Directed road closures tested | 2,303 |
| Closures reducing maximum flow | 56 |
| Closures with no capacity loss | 2,247 |
| Selected minimum-cut roads causing loss | 55 |
| Largest capacity loss (cars/hour) | 1,600 |
| Lowest remaining maximum flow | 44,000 |
| Largest percentage loss | 3.51% |

Three directed road edges caused the largest reduction
in maximum flow:

| Road Edge ID | Capacity Lost (cars/hour) | In Selected Minimum Cut? |
|---|---:|---|
| 3870 | 1,600 | Yes |
| 4154 | 1,600 | No |
| 4284 | 1,600 | Yes |

Closing any of these three road edges individually
reduced maximum flow from 45,600 to 44,000 cars/hour.

Unlike the previous single-exit model, no individual
directed-road closure reduced maximum flow to zero.

Roads 4154 and 4284 are consecutive Palisades Drive
segments, each with a modeled capacity of 1,600 cars/hour.
Although road 4154 was outside the selected minimum cut,
additional NetworkX verification confirmed that it
belongs to an alternative minimum cut of equal capacity.

These results partly support H2. All 55 roads in the
selected minimum cut reduced maximum flow when closed.
However, the only damaging closure outside the selected
cut belonged to another minimum cut.

We did not observe a damaging closure involving a road
outside every minimum cut. Nevertheless, examining only
one minimum cut is insufficient to identify all damaging
individual road closures.

These results describe the behavior of the simplified
evacuation network rather than actual road-closure
conditions during a wildfire.

**Figure 3:** `results/e2/e2_top_closures.png`

## E3: Road Widening Analysis

We tested increasing the capacity of each of the 2,303
physical directed road edges individually by 800 cars/hour
in the augmented Pacific Palisades evacuation network.
Artificial super-source and super-sink connections were
excluded from the widening tests.

The baseline maximum flow was 45,600 cars/hour, and
the selected minimum cut contained 55 directed road edges.

| Measurement | Result |
|---|---:|
| Directed road widenings tested | 2,303 |
| Roads with positive capacity gain | 54 |
| Roads with zero capacity gain | 2,249 |
| Largest capacity gain (cars/hour) | 800 |
| Maximum flow after best widening | 46,400 |
| Best widening candidates in selected cut | 54/54 |

All 54 beneficial road widenings increased maximum flow
by 800 cars/hour and belonged to the selected minimum cut.

However, road 4284 also belonged to the selected minimum
cut and produced no improvement when widened from 1,600
to 2,400 cars/hour. Road 4154 remained a limiting
bottleneck along the same Palisades Drive corridor.

Additional NetworkX verification confirmed that both
roads belong to minimum cuts of equal capacity,
demonstrating the existence of multiple minimum cuts.

To better understand these results, we also tested
smaller synthetic networks.

| Network | Baseline Maximum Flow | Best Widening Gain |
|---|---:|---:|
| Pacific Palisades evacuation network | 45,600 | 800 |
| Equal bottlenecks | 100 | 0 |
| Single bottleneck | 100 | 800 |

In the equal-bottleneck network, widening one road did
not improve maximum flow because another bottleneck
continued to limit capacity. In the single-bottleneck
network, widening the limiting road increased maximum
flow from 100 to 900 cars/hour.

These results support H3. Minimum-cut membership is
useful for identifying potential widening candidates,
but it does not guarantee an increase in maximum flow.

The brute-force experiment demonstrates that alternative
minimum cuts can prevent improvements when only one
road is widened.

These results represent hypothetical capacity improvements,
not verified engineering or road-widening recommendations.

**Figure 4:** `results/e3/e3_widening_comparison.png` — Widening gains for synthetic bottleneck networks.

## Road-Capacity Sensitivity Analysis

We evaluated how alternative road-capacity assumptions
affect the Pacific Palisades evacuation model.

The baseline uses estimated capacities of 800 cars/hour
per directional lane. In a separate sensitivity scenario,
we applied illustrative multipliers based on road
classification, ranging from 1.00 for residential roads
to 2.00 for trunk roads.

| Measurement | Baseline | Road-type scenario |
|---|---:|---:|
| Maximum flow (cars/hour) | 45,600 | 50,800 |
| Nodes | 876 | 876 |
| Edges | 3,121 | 3,121 |

The alternative scenario increased the capacities of
408 directed road edges, adding 190,400 cars/hour
across individual edge capacities.

However, maximum flow increased by only 5,200 cars/hour
(11.40%). This demonstrates that increasing individual
road capacities does not produce an equivalent increase
in overall network throughput because other bottlenecks
continue to limit maximum flow.

NetworkX independently confirmed the maximum-flow
results for both capacity scenarios.

The road-type multipliers are illustrative sensitivity
parameters rather than Highway Capacity Manual-calibrated
capacities. The analysis does not establish actual
evacuation throughput or safety.

## Strengths and Limitations

One strength of our experiments is that we tested the
algorithms on both synthetic networks and real geographic
road-network data. Our expanded synthetic benchmarks used
six network sizes, three random seeds, and three capacity
settings, allowing us to compare algorithm performance
under different conditions.

We also tested all 2,303 physical directed road edges
individually for closures and widening.

Another strength is that E1, E2, and E3 used the same
augmented evacuation network. We connected 785 reachable
residential starting nodes to an artificial super-source
and 33 boundary exit nodes to an artificial super-sink.

The committed road-network snapshot improves experimental
reproducibility. Independent NetworkX validation also
confirmed the maximum-flow results.

However, our model has several limitations. Road
capacities were estimated rather than measured, with
1,105 road edges missing lane information and 74
containing ambiguous list-valued lane counts.

We used a simplified baseline capacity assumption of
800 cars/hour per directional lane. Alternative capacity
scenarios were evaluated separately.

The downloaded study area is approximately six kilometers
across and includes parts of Santa Monica. Therefore,
the modeled residential origins do not exclusively
represent Pacific Palisades residents.

The 33 boundary exits have not been independently
verified as safe evacuation destinations or designated
shelters. The baseline assumes unrestricted discharge
at these exits, which may overestimate network throughput
when downstream road capacities are limited.

The artificial super-source connections allow flow from
residential intersections without modeling actual
household demand or vehicle availability.

The baseline E1, E2, and E3 experiments do not explicitly
model traffic-signal operations, intersection delays,
travel times, traffic queues, shelter capacity, or
changing wildfire conditions.

Separate exploratory sensitivity scenarios evaluate
signalized-intersection constraints and limited outbound
road capacities. These scenarios remain simplified and
are not calibrated against observed traffic conditions.

Closing one directed road edge is not necessarily
equivalent to closing an entire physical street.
We did not evaluate simultaneous road closures or
combinations of road widenings in E2 and E3.

Therefore, the baseline maximum flow of 45,600 cars/hour
represents idealized throughput under our network
assumptions, not the number of people who could safely
evacuate during a real wildfire.

Overall, Edmonds-Karp generally performed better on
larger synthetic networks, while Ford-Fulkerson remained
competitive and performed better on the tested Pacific
Palisades network.

Our road-closure results demonstrate that examining
only one minimum cut may overlook damaging closures.
Our widening results also demonstrate that membership
in a minimum cut does not guarantee that widening
a road will increase maximum flow.

### Road-Capacity and Exit-Corridor Sensitivity

The Pacific Palisades evacuation model uses estimated
roadway capacities based on directional lane counts.
The baseline assumes 800 vehicles per hour per
directional lane.

The updated 33-exit model produced a maximum flow of
45,600 vehicles per hour.

Minimum-cut analysis identified a directed segment
of Palisades Drive as one of the limiting connections.
A second consecutive segment was also fully utilized,
with both segments having a capacity of 1,600 vehicles
per hour.

To evaluate the influence of roadway-capacity assumptions,
we adjusted both Palisades Drive segments simultaneously.

| Capacity per directional lane | Corridor segment capacity | Network maximum flow |
|---:|---:|---:|
| 600 | 1,200 | 45,200 |
| 800 | 1,600 | 45,600 |
| 1,000 | 2,000 | 46,000 |
| 1,200 | 2,400 | 46,400 |

All capacity measurements are expressed in vehicles
per hour.

Increasing the assumed per-lane capacity from 600 to
1,200 increased overall maximum flow from 45,200 to
46,400 vehicles per hour, an improvement of approximately
2.65%.

Unlike the previous single-exit model, the updated
network does not depend entirely on the Palisades
Drive corridor. Other boundary exits provide additional
paths through the network.

These results also help explain the E3 findings.
Widening one Palisades Drive segment may produce no
improvement because another consecutive segment
continues to limit flow.

The capacity assumptions are illustrative and do not
represent measured traffic capacity.

### HCM-Informed Intersection Sensitivity

We also evaluated an exploratory scenario that introduces
capacity constraints at identified signalized intersections.

Using node splitting, each signalized intersection is
represented by separate entry and exit nodes connected
by a capacity-limited edge.

We assumed one directional lane, a saturation flow of
1,900 vehicles per hour per lane, and a green-time
ratio of 0.5. These assumptions result in an illustrative
intersection capacity of 950 vehicles per hour.

| Scenario | Maximum flow (cars/hour) |
|---|---:|
| Baseline | 45,600 |
| HCM-informed | 44,300 |
| Capacity reduction | 1,300 |
| Percentage reduction | 2.85% |

Ford-Fulkerson, Edmonds-Karp, and NetworkX returned
the same HCM-informed maximum flow.

These results demonstrate that introducing simplified
signalized-intersection capacity constraints can reduce
modeled evacuation throughput.

The capacity methodology was informed by Federal Highway
Administration guidance on roadway capacity and
signalized-intersection operations.

However, the assumed parameters are illustrative rather
than calibrated Highway Capacity Manual values.

The available OpenStreetMap data does not provide
complete signal timing, intersection lane groups,
turning movements, or observed traffic volumes.

Therefore, this scenario is an exploratory sensitivity
analysis rather than a complete HCM analysis or a
validated real-world evacuation forecast.

### Outbound Boundary-Capacity Sensitivity

The baseline evacuation model assumes unrestricted
discharge at the 33 boundary exit nodes.

To evaluate this assumption, we performed an additional
sensitivity experiment using the estimated capacities
of the 47 directed outbound road connections identified
during the boundary-crossing analysis.

These connections are preserved in
`data/palisades_exit_connections.csv`.

We aggregated the estimated outbound road capacities
at each boundary exit and introduced capacity-limited
connections before constructing the artificial super-sink.

| Measurement | Result |
|---|---:|
| Boundary exit nodes | 33 |
| Directed outbound connections | 47 |
| Combined estimated outbound capacity | 40,800 |
| Baseline maximum flow | 45,600 |
| Constrained maximum flow | 36,800 |
| Capacity reduction | 8,800 |
| Percentage reduction | 19.30% |

All capacity measurements are expressed in vehicles
per hour.

Ford-Fulkerson, Edmonds-Karp, and NetworkX independently
returned the same constrained maximum flow.

These results demonstrate that the assumed discharge
capacity at the study-area boundary can substantially
affect modeled evacuation throughput.

However, outbound road capacities are estimated rather
than measured. This scenario does not account for
downstream congestion, actual evacuation demand,
travel times, or changing wildfire conditions.

The original road-network snapshot and baseline
evacuation model remain unchanged.

This additional experiment is a sensitivity analysis
and does not replace the baseline E1, E2, and E3 results.
