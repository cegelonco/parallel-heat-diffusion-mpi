
import re
import csv
import statistics
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

files = {
    "Node1": [
        "results/part4/strong_scaling/p1_N512.log",
        "results/part4/strong_scaling/p2_strips_slot_trial1.log",
        "results/part4/strong_scaling/p2_strips_slot_trials23.log",
        "results/part4/strong_scaling/p2_blocks_slot.log",
    ],
    "Node2": [
        "results/part4/strong_scaling/local_heat-node2_N512.log"
    ],
    "Node3": [
        "results/part4/strong_scaling/local_heat-node3_N512.log"
    ],
}

data = defaultdict(list)

for node, paths in files.items():
    for path in paths:
        with open(path) as f:
            for line in f:
                if not line.startswith("decomp="):
                    continue

                method = re.search(r"decomp=(strips|blocks)", line)
                p = re.search(r"\bP=(\d+)", line)
                t = re.search(r"\bt_total=([0-9.eE+-]+)", line)

                if method and p and t:
                    key = (node, method.group(1), int(p.group(1)))
                    data[key].append(float(t.group(1)))

rows = []

for node in files:
    for method in ["strips", "blocks"]:
        a = data[(node, method, 1)]
        b = data[(node, method, 2)]

        if len(a) != 3 or len(b) != 3:
            raise ValueError(
                f"{node} {method}: expected 3 trials per process count"
            )

        t1 = statistics.median(a)
        t2 = statistics.median(b)

        rows.append([node, method, t1, t2, t1 / t2])

with open("results/part4/local_mpi_summary.csv",
          "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow([
        "Node", "Method", "P1_median_s",
        "P2_median_s", "Speedup"
    ])
    writer.writerows(rows)

labels = [f"{r[0]}\n{r[1]}" for r in rows]
x = list(range(len(rows)))
width = 0.35

plt.figure(figsize=(11, 6))
plt.bar([i-width/2 for i in x],
        [r[2] for r in rows], width, label="P=1")
plt.bar([i+width/2 for i in x],
        [r[3] for r in rows], width, label="P=2")

plt.xticks(x, labels)
plt.ylabel("Median runtime (seconds)")
plt.title("Local MPI Performance — N=512")
plt.legend()
plt.tight_layout()
plt.savefig("results/part4/local_mpi_comparison.png", dpi=200)

print("LOCAL MPI PERFORMANCE")
for node, method, t1, t2, speedup in rows:
    print(f"{node} {method}: P1={t1:.4f}s "
          f"P2={t2:.4f}s Speedup={speedup:.2f}x")

print("CSV and graph saved successfully!")

