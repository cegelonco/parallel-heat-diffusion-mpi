
import csv
from pathlib import Path
from statistics import median

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

results_dir = Path("results")

pairs = [
    "node1-node1",
    "node1-node2",
    "node1-node3",
    "node2-node3",
]

summary = []

plt.figure(figsize=(10, 6))

for pair in pairs:
    filename = results_dir / f"pingpong_{pair}_full.csv"

    measurements = {}

    with open(filename, newline="") as f:
        reader = csv.DictReader(f)

        for row in reader:
            size = int(row["bytes"])
            time_ms = float(row["oneway_ms"])

            measurements.setdefault(size, []).append(time_ms)

    medians = {
        size: median(times)
        for size, times in sorted(measurements.items())
    }

    # One-way time in seconds: t(m) = ts + m * tw

    # Estimate latency from the smallest messages
    small = [m for m in medians if m <= 128]
    latency_s = median(medians[m] / 1000 for m in small)

    # Estimate per-byte transfer cost using larger messages
    large = [m for m in medians if m >= 65536]

    numerator = sum(
        m * (medians[m] / 1000 - latency_s)
        for m in large
    )

    denominator = sum(m * m for m in large)

    tw = numerator / denominator

    bandwidth = (1 / tw / 1e6) if tw > 0 else float("nan")

    summary.append([
        pair,
        latency_s * 1000,
        bandwidth,
    ])

    plt.plot(
        list(medians.keys()),
        list(medians.values()),
        marker="o",
        label=pair,
    )

plt.xscale("log", base=2)
plt.yscale("log")
plt.xlabel("Message size (bytes)")
plt.ylabel("Median one-way time (ms)")
plt.title("MPI Ping-Pong Performance")
plt.legend()
plt.grid(True, which="both", alpha=0.3)

plt.tight_layout()
plt.savefig(results_dir / "pingpong_plot.png", dpi=200)

with open(results_dir / "network_summary.csv", "w", newline="") as f:
    writer = csv.writer(f)

    writer.writerow([
        "pair",
        "estimated_latency_ms",
        "estimated_bandwidth_MBps",
    ])

    writer.writerows(summary)

print("\nNetwork Performance Summary")
print("-" * 60)

for pair, latency, bandwidth in summary:
    print(
        f"{pair}: latency={latency:.3f} ms, "
        f"bandwidth={bandwidth:.3f} MB/s"
    )

print("\nGraph and summary saved in results/")

