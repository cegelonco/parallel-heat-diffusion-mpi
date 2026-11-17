
import math
import csv
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

path = Path("results/convergence_raw.txt")
rows = []

for line in path.read_text().splitlines():
    if "case=V" not in line:
        continue

    values = dict(
        item.split("=", 1)
        for item in line.split()
        if "=" in item
    )

    rows.append({
        "N": int(values["N"]),
        "steps": int(values["steps"]),
        "err_inf": float(values["err_inf"]),
        "err_l2h": float(values["err_l2h"]),
        "time": float(values["t_total"]),
    })

rows.sort(key=lambda row: row["N"])

if len(rows) != 5:
    raise ValueError("Expected 5 convergence results")

for i, row in enumerate(rows):
    row["h"] = 1.0 / row["N"]

    if i == 0:
        row["order_inf"] = ""
        row["order_l2h"] = ""
    else:
        previous = rows[i - 1]

        row["order_inf"] = math.log2(
            previous["err_inf"] / row["err_inf"]
        )

        row["order_l2h"] = math.log2(
            previous["err_l2h"] / row["err_l2h"]
        )

with open("results/convergence_table.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=[
        "N", "h", "steps", "err_inf", "err_l2h",
        "order_inf", "order_l2h", "time"
    ])

    writer.writeheader()
    writer.writerows(rows)

print("N     Error_inf       Error_L2        Order")

for row in rows:
    order = row["order_inf"]

    if order == "":
        order = "-"
    else:
        order = f"{order:.4f}"

    print(
        f"{row['N']:<5} "
        f"{row['err_inf']:.8e}  "
        f"{row['err_l2h']:.8e}  {order}"
    )

h = [row["h"] for row in rows]
err_inf = [row["err_inf"] for row in rows]
err_l2h = [row["err_l2h"] for row in rows]

reference = [
    err_inf[0] * (x / h[0])**2
    for x in h
]

plt.figure(figsize=(8, 6))

plt.loglog(h, err_inf, "o-", label="Infinity error")
plt.loglog(h, err_l2h, "s-", label="L2 error")
plt.loglog(h, reference, "--", label="O(h²) reference")

plt.xlabel("Grid spacing h")
plt.ylabel("Numerical error")
plt.title("Serial Heat Solver - Convergence Study")
plt.grid(True, which="both", alpha=0.3)
plt.legend()
plt.tight_layout()

plt.savefig("results/convergence_plot.png", dpi=200)

print("Convergence table and graph saved.")

