
"""Compare baseline and illustrative road-type capacity scenarios."""

import csv
from pathlib import Path

from evacuation_network import build_evacuation_network

from evac.edmonds_karp import edmonds_karp


def main():
    baseline, source, sink = build_evacuation_network("baseline")
    scenario, _, _ = build_evacuation_network("road_type")

    baseline_result = edmonds_karp(baseline, source, sink)
    scenario_result = edmonds_karp(scenario, source, sink)

    baseline_roads = list(baseline.roads())
    scenario_roads = list(scenario.roads())

    if len(baseline_roads) != len(scenario_roads):
        raise ValueError("Scenario road counts do not match")

    changed = 0
    added_capacity = 0

    for baseline_edge, scenario_edge in zip(
        baseline_roads, scenario_roads, strict=True
    ):
        if (
            baseline.tail(baseline_edge),
            baseline.head(baseline_edge),
        ) != (
            scenario.tail(scenario_edge),
            scenario.head(scenario_edge),
        ):
            raise ValueError("Scenario road ordering does not match")

        old = baseline.capacity(baseline_edge)
        new = scenario.capacity(scenario_edge)

        if new != old:
            changed += 1
            added_capacity += new - old

    output = Path("results/capacity_sensitivity.csv")
    output.parent.mkdir(parents=True, exist_ok=True)

    with output.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["scenario", "nodes", "edges", "max_flow"])
        writer.writerow([
            "baseline",
            baseline.num_nodes,
            baseline.num_edges,
            baseline_result.value,
        ])
        writer.writerow([
            "road_type",
            scenario.num_nodes,
            scenario.num_edges,
            scenario_result.value,
        ])

    print("Baseline maximum flow:", baseline_result.value)
    print("Road-type maximum flow:", scenario_result.value)
    print("Changed road edges:", changed)
    print("Added modeled edge capacity:", added_capacity)
    print("Results saved to:", output)


if __name__ == "__main__":
    main()
