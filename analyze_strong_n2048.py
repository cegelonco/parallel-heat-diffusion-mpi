
import csv
import re
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

folder = Path("results/part4/strong_scaling")
output = Path("results/part4")
N = 2048

# Serial Node1 reference
with open(output / "serial_node1_summary.csv") as f:
    serial = {
        int(r["N"]): float(r["median_seconds"])
        for r in csv.DictReader(f)
    }[N]

rows = []
verified = 0

for method in ("strips", "blocks"):
    for p in range(1, 7):
        placements = ("local",) if p == 1 else ("node", "slot")

        for placement in placements:
            totals = []
            comm_shares = []

            for trial in range(1, 4):
                log = folder / (
                    f"n2048_p{p}_{method}_{placement}_trial{trial}.log"
                )
                status = Path(str(log) + ".exit")

                if not log.exists() or not status.exists():
                    raise ValueError(f"Missing log/status: {log}")

                if status.read_text().strip() != "0":
                    raise ValueError(f"Failed trial: {log}")

                matches = []

                for line in log.read_text().splitlines():
                    if not line.startswith(f"decomp={method} "):
                        continue

                    fields = dict(re.findall(
                        r"([A-Za-z_]+)=([^\s]+)", line
                    ))

                    if (fields.get("P") == str(p)
                        and fields.get("N") == str(N)
                        and fields.get("steps") == "500"
                        and fields.get("case") == "2"):
                        matches.append(fields)

                if len(matches) != 1:
                    raise ValueError(f"Invalid summary: {log}")

                fields = matches[0]
                total = float(fields["t_total"])
                comm = float(fields["t_comm"])

                if total <= 0:
                    raise ValueError(f"Invalid runtime: {log}")

                totals.append(total)
                comm_shares.append(100 * comm / total)
                verified += 1

            median = statistics.median(totals)
            speedup = serial / median

            rows.append({
                "P": p,
                "method": method,
                "placement": placement,
                "median_s": median,
                "min_s": min(totals),
                "max_s": max(totals),
                "speedup": speedup,
                "efficiency_pct": 100 * speedup / p,
                "reported_comm_pct": statistics.median(comm_shares)
            })

assert verified == 66, f"Expected 66 trials, found {verified}"

csv_file = output / "strong_n2048_summary.csv"

with open(csv_file, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print("N=2048 STRONG SCALING")
print("P  Method   Mapping   Median(s)  Speedup  Efficiency")

for r in sorted(rows, key=lambda x: (x["P"], x["method"], x["placement"])):
    print(
        f'{r["P"]:<2} {r["method"]:<8} '
        f'{r["placement"]:<8} '
        f'{r["median_s"]:>9.4f} '
        f'{r["speedup"]:>8.4f} '
        f'{r["efficiency_pct"]:>8.2f}%'
    )

for metric, ylabel, filename in [
    ("median_s", "Median runtime (s)", "strong_n2048_runtime.png"),
    ("speedup", "Speedup", "strong_n2048_speedup.png"),
    ("efficiency_pct", "Efficiency (%)", "strong_n2048_efficiency.png"),
]:
    plt.figure(figsize=(9, 6))

    for method in ("strips", "blocks"):
        for placement in ("node", "slot"):
            selected = [
                r for r in rows
                if r["method"] == method and
                (r["placement"] == placement or r["P"] == 1)
            ]
            selected.sort(key=lambda r: r["P"])

            plt.plot(
                [r["P"] for r in selected],
                [r[metric] for r in selected],
                marker="o",
                label=f"{method} - {placement}"
            )

    if metric == "speedup":
        plt.plot(range(1, 7), range(1, 7),
                 "--", label="Ideal")

    if metric == "median_s":
        plt.yscale("log")

    plt.xlabel("MPI processes")
    plt.ylabel(ylabel)
    plt.xticks(range(1, 7))
    plt.title(f"N=2048 - {ylabel}")
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(output / filename, dpi=200)
    plt.close()

print(f"\nSUCCESS: {verified}/66 trials verified")
print("CSV and 3 graphs saved successfully!")

