
"""Audit lane-count completeness in the saved road network."""

from collections import Counter

import osmnx as ox

from experiments.road_capacity import conservative_lane_count


def main():
    graph = ox.load_graphml("data/palisades_roads_snapshot.graphml")
    counts = Counter()

    for _, _, data in graph.edges(data=True):
        lanes = data.get("lanes")

        if lanes is None:
            category = "missing"
        elif isinstance(lanes, list):
            category = "multiple_values"
        elif conservative_lane_count(lanes) is not None:
            category = "single_value"
        else:
            category = "invalid"

        counts[category] += 1

    print("LANE DATA QUALITY AUDIT")

    for category, count in sorted(counts.items()):
        print(f"{category}: {count}")

    print("Total road edges:", sum(counts.values()))


if __name__ == "__main__":
    main()
