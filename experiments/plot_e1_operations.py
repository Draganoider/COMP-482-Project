
"""Plot E1 edge scans normalized by theoretical complexity bounds."""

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
        scans = int(row["edges_scanned"])

        if row["algorithm"] == "Ford-Fulkerson":
            if flow > 0:
                measurements[nodes]["ff"].append(
                    scans / (edges * flow)
                )
        elif row["algorithm"] == "Edmonds-Karp":
            measurements[nodes]["ek"].append(
                scans / (nodes * edges**2)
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
    label="Ford-Fulkerson: scans / (E × max flow)",
)

plt.plot(
    sizes,
    ek_values,
    marker="o",
    label="Edmonds-Karp: scans / (V × E²)",
)

plt.xscale("log")
plt.yscale("log")

plt.xlabel("Number of nodes")
plt.ylabel("Edge scans / theoretical bound expression")
plt.title("E1: Operations Relative to Theoretical Bounds")
plt.legend()
plt.grid(True)

Path("results/e1").mkdir(parents=True, exist_ok=True)

plt.savefig(
    "results/e1/e1_operations.png",
    dpi=150,
    bbox_inches="tight",
)

plt.close()

print("Graph saved to results/e1/e1_operations.png")
