
import re
import csv
import statistics
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

nodes = ["node1", "node2", "node3"]
grid_sizes = [512, 1024, 2048, 4096, 8192]

results = {}

for node in nodes:
    path = f"results/part4/serial_{node}_initial.log"
    data = defaultdict(list)

    with open(path) as f:
        for line in f:
            if not line.startswith("decomp=serial"):
                continue

            n = re.search(r"\bN=(\d+)", line)
            t = re.search(r"\bt_total=([0-9.eE+-]+)", line)

            if n and t:
                data[int(n.group(1))].append(float(t.group(1)))

    if set(data) != set(grid_sizes):
        raise ValueError(f"{node}: unexpected grid sizes")

    results[node] = {}

    for n in grid_sizes:
        values = data[n]
        if len(values) != 3:
            raise ValueError(
                f"{node}, N={n}: expected 3 trials, got {len(values)}"
            )

        results[node][n] = {
            "median": statistics.median(values),
            "min": min(values),
            "max": max(values)
        }

print("SERIAL PERFORMANCE COMPARISON")
print("N       Node1(s)     Node2(s)     Node3(s)")

with open(
    "results/part4/serial_nodes_comparison.csv",
    "w", newline=""
) as f:
    writer = csv.writer(f)
    writer.writerow([
        "N", "node1_median_s",
        "node2_median_s", "node3_median_s"
    ])

    for n in grid_sizes:
        times = [results[node][n]["median"] for node in nodes]

        writer.writerow([n, *times])

        print(
            f"{n:<7} "
            + " ".join(f"{t:11.4f}" for t in times)
        )

plt.figure(figsize=(9, 6))

for node in nodes:
    times = [results[node][n]["median"] for n in grid_sizes]

    plt.plot(grid_sizes, times, marker="o", label=node)

plt.xscale("log", base=2)
plt.xticks(grid_sizes, [str(n) for n in grid_sizes])

plt.xlabel("Grid size N")
plt.ylabel("Median runtime (seconds)")
plt.title("Serial Heat Solver Performance — Three Machines")
plt.grid(True, alpha=0.3)
plt.legend()
plt.tight_layout()

plt.savefig(
    "results/part4/serial_nodes_comparison.png",
    dpi=200
)

print("\nCSV and comparison graph saved successfully!")

