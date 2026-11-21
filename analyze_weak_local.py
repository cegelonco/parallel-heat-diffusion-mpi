
import csv
import re
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

folder = Path("results/part4/weak_scaling")
output = Path("results/part4")
rows = []

for method in ("strips", "blocks"):
    for p, n in [(1, 1024), (2, 1448)]:
        times = []
        comm_shares = []

        for trial in range(1, 4):
            log = folder / f"local_p{p}_{method}_trial{trial}.log"
            status = Path(str(log) + ".exit")

            if not log.exists() or not status.exists():
                raise ValueError(f"Missing file: {log}")

            if status.read_text().strip() != "0":
                raise ValueError(f"Failed trial: {log}")

            matches = []

            for line in log.read_text().splitlines():
                if not line.startswith(f"decomp={method} "):
                    continue

                fields = dict(re.findall(
                    r"([A-Za-z_][A-Za-z_0-9]*)=([^\s]+)", line
                ))

                if (fields.get("P") == str(p)
                    and fields.get("N") == str(n)
                    and fields.get("steps") == "500"):
                    matches.append(fields)

            if len(matches) != 1:
                raise ValueError(f"Invalid summary: {log}")

            total = float(matches[0]["t_total"])
            comm = float(matches[0]["t_comm"])

            if total <= 0:
                raise ValueError(f"Invalid runtime: {log}")

            times.append(total)
            comm_shares.append(100 * comm / total)

        rows.append({
            "method": method,
            "P": p,
            "N": n,
            "median_s": statistics.median(times),
            "min_s": min(times),
            "max_s": max(times),
            "reported_comm_pct": statistics.median(comm_shares)
        })

for method in ("strips", "blocks"):
    baseline = next(
        r["median_s"] for r in rows
        if r["method"] == method and r["P"] == 1
    )

    for r in rows:
        if r["method"] == method:
            r["weak_efficiency_pct"] = 100 * baseline / r["median_s"]

with open(output / "weak_local_summary.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print("LOCAL WEAK SCALING RESULTS")
print("Method   P   N      Median(s)  Weak efficiency")

for r in rows:
    print(
        f'{r["method"]:<8} {r["P"]:<3} '
        f'{r["N"]:<6} {r["median_s"]:>9.4f} '
        f'{r["weak_efficiency_pct"]:>9.2f}%'
    )

plt.figure(figsize=(8, 5))

for method in ("strips", "blocks"):
    selected = [r for r in rows if r["method"] == method]
    selected.sort(key=lambda r: r["P"])

    plt.plot(
        [r["P"] for r in selected],
        [r["median_s"] for r in selected],
        marker="o",
        label=method
    )

plt.xlabel("MPI processes")
plt.ylabel("Median runtime (seconds)")
plt.title("Local Weak Scaling - 500 Steps")
plt.xticks([1, 2])
plt.grid(True, alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig(output / "weak_local_runtime.png", dpi=200)
plt.close()

print("\n12/12 local trials verified.")
print("CSV and graph saved successfully!")

