"""Measure sensitivity to estimated outbound boundary capacities."""

import csv
from collections import defaultdict
from pathlib import Path

from evacuation_network import CANDIDATE_EXITS, build_evacuation_network

from evac.edmonds_karp import edmonds_karp
from evac.network import FlowNetwork

ROOT = Path(__file__).resolve().parents[1]
EXIT_DATA = ROOT / "data" / "palisades_exit_connections.csv"
OUTPUT = ROOT / "results" / "outbound_capacity_sensitivity.csv"


def load_exit_capacities():
    capacities = defaultdict(int)

    with EXIT_DATA.open(newline="") as file:
        for row in csv.DictReader(file):
            node = int(row["exit_node"])
            capacities[node] += int(row["estimated_capacity"])

    if set(capacities) != set(CANDIDATE_EXITS):
        raise ValueError("Boundary data does not match configured exits")

    return dict(capacities)


def build_constrained_network(baseline, source, sink, capacities):
    network = FlowNetwork()

    origins = [
        baseline.head(edge)
        for edge in baseline.edges()
        if baseline.tail(edge) == source
    ]

    for node in baseline.nodes():
        if node not in (source, sink):
            network.add_node(node)

    for edge in baseline.roads():
        network.add_edge(
            baseline.tail(edge),
            baseline.head(edge),
            baseline.capacity(edge),
        )

    outside_nodes = []

    for node, capacity in sorted(capacities.items()):
        outside = ("outside", node)
        network.add_edge(node, outside, capacity)
        outside_nodes.append(outside)

    return network.with_super_terminals(
        sources=origins,
        sinks=outside_nodes,
    )


def main():
    capacities = load_exit_capacities()

    baseline, source, sink = build_evacuation_network()

    constrained = build_constrained_network(
        baseline, source, sink, capacities
    )

    baseline_flow = edmonds_karp(baseline, source, sink).value
    constrained_flow = edmonds_karp(
        constrained, source, sink
    ).value

    total = sum(capacities.values())
    reduction = baseline_flow - constrained_flow
    percentage = 100 * reduction / baseline_flow

    assert constrained_flow <= total
    assert constrained_flow <= baseline_flow

    print("Exit nodes:", len(capacities))
    print("Total estimated outbound capacity:", total)
    print("Baseline maximum flow:", baseline_flow)
    print("Constrained maximum flow:", constrained_flow)
    print("Capacity reduction:", reduction)
    print(f"Percentage reduction: {percentage:.2f}%")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([
            "scenario",
            "exit_nodes",
            "maximum_flow",
            "outbound_capacity_limit",
        ])
        writer.writerow([
            "baseline", len(capacities), baseline_flow, ""
        ])
        writer.writerow([
            "constrained", len(capacities), constrained_flow, total
        ])

    print("Results saved to:", OUTPUT)


if __name__ == "__main__":
    main()
