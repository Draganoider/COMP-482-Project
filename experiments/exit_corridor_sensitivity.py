
"""Measure sensitivity to the Palisades Drive exit-corridor capacity."""

import csv
from pathlib import Path

from evacuation_network import build_evacuation_network

from evac.edmonds_karp import edmonds_karp

EXIT_CORRIDOR = {
    (6792233611, 4003072065),
    (4003072065, 14109380556),
}

CAPACITY_PER_LANE = (600, 800, 1000, 1200)
DIRECTIONAL_LANES = 2


def main():
    results = []

    for per_lane in CAPACITY_PER_LANE:
        network, source, sink = build_evacuation_network("baseline")

        updated = 0

        for edge in network.roads():
            road = (network.tail(edge), network.head(edge))

            if road in EXIT_CORRIDOR:
                network.set_capacity(
                    edge,
                    DIRECTIONAL_LANES * per_lane,
                )
                updated += 1

        if updated != len(EXIT_CORRIDOR):
            raise ValueError("Some exit-corridor segments were not found")

        result = edmonds_karp(network, source, sink)

        results.append([
            per_lane,
            DIRECTIONAL_LANES * per_lane,
            result.value,
        ])

        print(
            f"{per_lane} vehicles/hour/lane: "
            f"maximum flow = {result.value}"
        )

    output = Path("results/exit_corridor_sensitivity.csv")
    output.parent.mkdir(parents=True, exist_ok=True)

    with output.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([
            "capacity_per_directional_lane",
            "corridor_edge_capacity",
            "maximum_flow",
        ])
        writer.writerows(results)

    print("Results saved to:", output)


if __name__ == "__main__":
    main()
