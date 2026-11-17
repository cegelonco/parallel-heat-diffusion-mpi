
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

folder = Path("results/stability")
N = 64

files = [
    ("stable_200.bin", "Stable: r=0.2, 200 steps"),
    ("unstable_100.bin", "Unstable: 100 steps"),
    ("unstable_150.bin", "Unstable: 150 steps"),
    ("unstable_200.bin", "Unstable: 200 steps"),
]

fig, axes = plt.subplots(2, 2, figsize=(11, 9))

for ax, (filename, title) in zip(axes.flat, files):

    data = np.fromfile(folder / filename, dtype="<f8")
    u = data.reshape((N + 1, N + 1))

    minimum = u.min()
    maximum = u.max()

    print(f"{filename}: min={minimum:.4f}, max={maximum:.4f}")

    image = ax.imshow(
        u,
        cmap="coolwarm",
        origin="lower",
        vmin=min(0, minimum),
        vmax=max(1, maximum),
    )

    ax.set_title(title)
    ax.set_xlabel("Grid position x")
    ax.set_ylabel("Grid position y")

    fig.colorbar(image, ax=ax, label="Temperature")

plt.suptitle("Heat Equation - Stability Experiment")
plt.tight_layout()

plt.savefig(
    folder / "stability_comparison.png",
    dpi=200
)

print("Stability comparison saved successfully!")

