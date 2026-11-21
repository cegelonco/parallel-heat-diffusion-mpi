
import csv
import re
import statistics
from pathlib import Path
from collections import defaultdict

folder = Path("results/part4/strong_scaling")
output = Path("results/part4")

measurements = []

pattern = re.compile(
    r"n(\d+)_p(\d+)_(strips|blocks)_"
    r"(local|node|slot)_trial(\d+)\.log"
)

for log in sorted(folder.glob("n*_p*_*.log")):
    match = pattern.fullmatch(log.name)

    if not match:
        continue

    status = Path(str(log) + ".exit")

    if not status.exists():
        continue

    if status.read_text().strip() != "0":
        continue

    N, P, method, placement, trial = match.groups()

    lines = [
        line for line in log.read_text().splitlines()
        if line.startswith(f"decomp={method} ")
    ]

    if len(lines) != 1:
        continue

    fields = dict(re.findall(
        r"([A-Za-z_][A-Za-z_0-9]*)=([^\s]+)",
        lines[0]
    ))

    if (fields.get("N") != N or
        fields.get("P") != P or
        fields.get("steps") != "500"):
        continue

    total = float(fields["t_total"])
    comp = float(fields["t_comp"])
    comm = float(fields["t_comm"])

    if total <= 0:
        continue

    measurements.append({
        "N": int(N),
        "P": int(P),
        "method": method,
        "placement": placement,
        "trial": int(trial),
        "t_total": total,
        "t_comp": comp,
        "t_comm": comm,
        "comm_percent": 100 * comm / total
    })

if not measurements:
    raise RuntimeError("No verified benchmark logs found")

output.mkdir(parents=True, exist_ok=True)

with open(output / "communication_trials.csv", "w",
          newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=measurements[0].keys()
    )
    writer.writeheader()
    writer.writerows(measurements)

groups = defaultdict(list)

for row in measurements:
    key = (
        row["N"], row["P"],
        row["method"], row["placement"]
    )
    groups[key].append(row)

print("MPI COMMUNICATION ANALYSIS")
print("N     P  Method  Placement  Trials  Comm share")

summary = []

for key, values in sorted(groups.items()):
    n, p, method, placement = key

    share = statistics.median(
        x["comm_percent"] for x in values
    )

    summary.append({
        "N": n,
        "P": p,
        "method": method,
        "placement": placement,
        "trials": len(values),
        "median_comm_percent": share,
        "complete": len(values) == 3
    })

    print(
        f"{n:<5} {p:<2} {method:<7} "
        f"{placement:<9} {len(values):<6} "
        f"{share:.2f}%"
    )

with open(output / "communication_summary.csv", "w",
          newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=summary[0].keys()
    )
    writer.writeheader()
    writer.writerows(summary)

print("\nCommunication CSV files saved successfully!")
print(f"Verified trial records: {len(measurements)}")

