
import math
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

x = 1.0
exact = -math.sin(x)

h_values = []
errors = []

print("h          Absolute Error")
print("-------------------------")

with open("results/roundoff_table.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["h", "absolute_error"])

    for k in range(1, 11):
        h = 10.0 ** (-k)

        approx = (
            math.sin(x + h)
            - 2 * math.sin(x)
            + math.sin(x - h)
        ) / (h * h)

        error = abs(approx - exact)

        h_values.append(h)
        errors.append(error)

        writer.writerow([h, error])
        print(f"{h:.1e}    {error:.8e}")

best = errors.index(min(errors))

print(f"\nSmallest measured error: {errors[best]:.8e}")
print(f"At h = {h_values[best]:.1e}")

plt.figure(figsize=(8, 6))
plt.loglog(h_values, errors, "o-", label="Measured error")

plt.xlabel("Grid spacing h")
plt.ylabel("Absolute error")
plt.title("Task 3.5 - Round-off vs Truncation Error")
plt.grid(True, which="both", alpha=0.3)
plt.legend()
plt.tight_layout()

plt.savefig("results/roundoff_plot.png", dpi=200)

print("\nGraph saved to results/roundoff_plot.png")

