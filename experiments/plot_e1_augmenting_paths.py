
"""Plot E1 augmenting paths normalized by theoretical bounds."""

import csv
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

measurements = defaultdict(lambda: {"ff": [], "ek": []})

with open("results/e1/e1_max_flow_runs.csv", newline="") as file:
    for row in csv.DictReader(file):
        nodes = int(row["nodes"])
        edges = int(row["edges"])
        flow = int(row["max_flow"])
        paths = int(row["augmenting_paths"])

        if row["algorithm"] == "Ford-Fulkerson":
            if flow > 0:
                measurements[nodes]["ff"].append(
                    paths / flow
                )
        elif row["algorithm"] == "Edmonds-Karp":
            measurements[nodes]["ek"].append(
                paths / (nodes * edges)
            )

sizes = sorted(measurements)

ff_values = [
    statistics.median(measurements[n]["ff"])
    for n in sizes
]

ek_values = [
    statistics.median(measurements[n]["ek"])
    for n in sizes
]

plt.figure()

plt.plot(
    sizes,
    ff_values,
    marker="o",
    label="Ford-Fulkerson: paths / max flow",
)

plt.plot(
    sizes,
    ek_values,
    marker="o",
    label="Edmonds-Karp: paths / (V × E)",
)

plt.xscale("log")
plt.yscale("log")

plt.xlabel("Number of nodes")
plt.ylabel("Augmenting paths / theoretical bound expression")
plt.title("E1: Augmenting Paths Relative to Theoretical Bounds")
plt.legend()
plt.grid(True)

Path("results/e1").mkdir(parents=True, exist_ok=True)

plt.savefig(
    "results/e1/e1_augmenting_paths.png",
    dpi=150,
    bbox_inches="tight",
)

plt.close()

print("Graph saved to results/e1/e1_augmenting_paths.png")
