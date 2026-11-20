
import re
import csv
import statistics
from pathlib import Path

folder = Path("results/part4/strong_scaling")
rows = []

print("N=512 SLOT PERFORMANCE")
print("P  Method   Median(s)   Min(s)   Max(s)")

for p in range(2, 7):
    for method in ["strips", "blocks"]:
        times = []

        for trial in range(1, 4):
            log = folder / f"p{p}_{method}_LAN_slot_trial{trial}.log"
            status = Path(str(log) + ".exit")

            if not log.exists() or not status.exists():
                raise ValueError(f"Missing trial: {log}")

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
                    and fields.get("N") == "512"
                    and fields.get("steps") == "500"):
                    matches.append(float(fields["t_total"]))

            if len(matches) != 1:
                raise ValueError(f"Invalid timing summary: {log}")

            times.append(matches[0])

        median = statistics.median(times)

        rows.append([
            p, method, median, min(times), max(times)
        ])

        print(
            f"{p:<2} {method:<8} {median:>9.4f} "
            f"{min(times):>9.4f} {max(times):>9.4f}"
        )

with open("results/part4/slot_n512_summary.csv",
          "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow([
        "P", "method", "median_s", "min_s", "max_s"
    ])
    writer.writerows(rows)

print("All 30 trials verified. CSV saved successfully.")

