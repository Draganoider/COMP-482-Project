
import csv
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

# Group benchmark results by network size
results = defaultdict(lambda: {"ff": [], "ek": []})

with open("results/e1/e1_max_flow.csv", newline="") as file:
    reader = csv.DictReader(file)

    for row in reader:
        n = int(row["nodes"])
        results[n]["ff"].append(float(row["ff_median_ms"]))
        results[n]["ek"].append(float(row["ek_median_ms"]))

# Calculate one median per network size
nodes = sorted(results)

ff_times = [
    statistics.median(results[n]["ff"])
    for n in nodes
]

ek_times = [
    statistics.median(results[n]["ek"])
    for n in nodes
]

# Plot both algorithms
plt.plot(nodes, ff_times, marker="o", label="Ford-Fulkerson")
plt.plot(nodes, ek_times, marker="o", label="Edmonds-Karp")

plt.xscale("log")
plt.yscale("log")

plt.xlabel("Number of nodes")
plt.ylabel("Median running time (ms)")
plt.title("E1: Maximum-Flow Algorithm Performance")
plt.legend()
plt.grid(True)

# Save the graph
Path("results/e1").mkdir(parents=True, exist_ok=True)
plt.savefig("results/e1/e1_max_flow.png", dpi=150, bbox_inches="tight")
# A vector copy for the report, sharp at any zoom.
plt.savefig("results/e1/e1_max_flow.svg", bbox_inches="tight")

print("Graph saved to results/e1/e1_max_flow.png")
