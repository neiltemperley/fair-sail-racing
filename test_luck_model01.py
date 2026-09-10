# import matplotlib.pyplot as plt

# # Residuals from old method (common-luck removed)
# res_old = df["residual_old"].unstack("Boat")

# # Residuals reconstructed from new SVD method
# E_centered = E - E.mean(axis=0)
# # Reconstruct first factor component
# reconstructed = np.outer(boat_risk.values, race_difficulty.values)
# res_new = pd.DataFrame(reconstructed, index=E.index, columns=E.columns)

# # Plot
# fig, axes = plt.subplots(1, 2, figsize=(12, 4), sharey=True)

# res_old.plot(ax=axes[0], marker='o', title="Old method (common luck removed)")
# axes[0].set_xlabel("Race")
# axes[0].set_ylabel("Residual")
# axes[0].legend(title="Boat")

# res_new.plot(ax=axes[1], marker='o', title="New SVD risk-loading method")
# axes[1].set_xlabel("Race")
# axes[1].legend(title="Boat")

# plt.tight_layout()
# plt.show()

import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D

# Small example residuals: boats A, B, C; races 1,2,3
E = np.array([
    [1, 2, 3],  # Boat A
    [2, 4, 6],  # Boat B (aggressive)
    [0, 1, 1],  # Boat C
])

boats = ["A", "B", "C"]

# SVD
U, S, Vt = np.linalg.svd(E, full_matrices=False)
direction = Vt[0]  # first singular vector

# Plot boats in 3D race-space
fig = plt.figure(figsize=(8, 6))
ax = fig.add_subplot(111, projection='3d')
ax.scatter(E[:, 0], E[:, 1], E[:, 2], color='blue', s=50)

# Annotate boats
for i, b in enumerate(boats):
    ax.text(E[i, 0] + 0.05, E[i, 1] + 0.05, E[i, 2] + 0.05, b)

# Plot first SVD direction through the mean
mean_point = E.mean(axis=0)
t = np.linspace(-1, 1, 10)
line = mean_point + np.outer(t, direction)
ax.plot(line[:, 0],
        line[:, 1],
        line[:, 2],
        color='red',
        linewidth=2,
        label='SVD direction')

ax.set_xlabel("Race 1 residual")
ax.set_ylabel("Race 2 residual")
ax.set_zlabel("Race 3 residual")
ax.set_title("Residuals in race-space with first SVD direction")
ax.legend()
# Always save plots
plt.tight_layout()
plt.savefig("zresidual_svd_plot.png", dpi=150)

# Only call show if you know the environment supports it
try:
    plt.show()
except:
    pass
