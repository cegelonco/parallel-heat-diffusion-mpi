
import re
import csv
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

folder = Path("results/part4/strong_scaling")
output = Path("results/part4")

with open(output / "serial_node1_summary.csv") as f:
    baseline = {
        int(row["N"]): float(row["median_seconds"])
        for row in csv.DictReader(f)
    }[512]

results = []

def read_time(path, method, p):
    text = Path(path).read_text()
    times = []

    for line in text.splitlines():
        if not line.startswith(f"decomp={method} "):
            continue

        process = re.search(r"\bP=(\d+)", line)
        grid = re.search(r"\bN=(\d+)", line)
        steps = re.search(r"\bsteps=(\d+)", line)
        time = re.search(r"\bt_total=([0-9.eE+-]+)", line)

        if (process and grid and steps and time
                and int(process.group(1)) == p
                and int(grid.group(1)) == 512
                and int(steps.group(1)) == 500):
            times.append(float(time.group(1)))

    return times

for method in ["strips", "blocks"]:
    for p in range(1, 7):

        if p == 1:
            values = read_time(folder / "p1_N512.log", method, p)
        else:
            values = []
            for trial in range(1, 4):
                path = folder / f"p{p}_{method}_LAN_trial{trial}.log"
                trial_values = read_time(path, method, p)
                if len(trial_values) != 1:
                    raise ValueError(f"Invalid result: {path}")
                values.extend(trial_values)

        if len(values) != 3:
            raise ValueError(
                f"{method} P={p}: expected 3 results, got {len(values)}"
            )

        median = statistics.median(values)
        speedup = baseline / median
        efficiency = 100 * speedup / p

        results.append({
            "method": method,
            "P": p,
            "median_s": median,
            "min_s": min(values),
            "max_s": max(values),
            "speedup": speedup,
            "efficiency_percent": efficiency,
            "placement": "local" if p == 1 else "LAN-node"
        })

with open(output / "strong_n512_summary.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=results[0].keys())
    writer.writeheader()
    writer.writerows(results)

for method in ["strips", "blocks"]:
    rows = [r for r in results if r["method"] == method]
    plt.plot(
        [r["P"] for r in rows],
        [r["median_s"] for r in rows],
        marker="o",
        label=method
    )

plt.yscale("log")
plt.xlabel("Number of MPI processes")
plt.ylabel("Median runtime (seconds, log scale)")
plt.title("Strong Scaling - N=512, 500 Steps")
plt.xticks(range(1, 7))
plt.grid(True, alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig(output / "strong_n512_runtime.png", dpi=200)
plt.close()

for method in ["strips", "blocks"]:
    rows = [r for r in results if r["method"] == method]
    plt.plot(
        [r["P"] for r in rows],
        [r["speedup"] for r in rows],
        marker="o",
        label=method
    )

plt.plot(range(1, 7), range(1, 7), "--", label="Ideal")
plt.yscale("log")
plt.xlabel("Number of MPI processes")
plt.ylabel("Speedup (log scale)")
plt.title("Speedup vs Serial Node1 - N=512")
plt.xticks(range(1, 7))
plt.grid(True, alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig(output / "strong_n512_speedup.png", dpi=200)
plt.close()

print("P   Method     Median(s)    Speedup    Efficiency")
for r in sorted(results, key=lambda x: (x["P"], x["method"])):
    print(
        f'{r["P"]:<3} {r["method"]:<10} '
        f'{r["median_s"]:>10.4f} '
        f'{r["speedup"]:>10.4f} '
        f'{r["efficiency_percent"]:>9.2f}%'
    )

print("CSV and both graphs saved successfully!")

