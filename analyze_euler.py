
import math
import csv

LAMBDA = 50.0
T = 1.0

def forward_euler(steps):
    dt = T / steps
    u = 1.0

    for _ in range(steps):
        u = u * (1 - LAMBDA * dt)

    return u

def backward_euler(steps):
    dt = T / steps
    u = 1.0

    for _ in range(steps):
        u = u / (1 + LAMBDA * dt)

    return u


exact = math.exp(-LAMBDA * T)

print("TASK 4.1 - FORWARD AND BACKWARD EULER")
print("Exact solution at t=1:", exact)

# Part (b): Stability experiment
print("\nFORWARD EULER - STABILITY")
print("dt       Final value")

for steps in [50, 25, 20]:
    dt = T / steps
    result = forward_euler(steps)
    print(f"{dt:.4f}   {result:.8e}")

# Part (c): Convergence experiment
print("\nFORWARD EULER - CONVERGENCE")
print("dt         Error          Order")

previous = None
rows = []

for steps in [5000, 10000, 20000, 40000, 80000]:
    dt = T / steps
    result = forward_euler(steps)
    error = abs(result - exact)

    order = (
        math.log2(previous / error)
        if previous is not None else None
    )

    order_text = f"{order:.4f}" if order is not None else "-"

    print(f"{dt:.8f}  {error:.8e}  {order_text}")

    rows.append([dt, error, order])
    previous = error

with open("results/euler_convergence.csv", "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["dt", "absolute_error", "observed_order"])
    writer.writerows(rows)

# Part (d): Backward Euler stability
print("\nBACKWARD EULER - STABILITY")
print("dt       Final value")

for steps in [20, 10, 5]:
    dt = T / steps
    result = backward_euler(steps)
    print(f"{dt:.4f}   {result:.8e}")

print("\nResults saved to results/euler_convergence.csv")

