"""Render research figures using only the published per-seed and per-step measurements."""

import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(sys.argv[1])
ARMS = ["disabled", "record", "recall", "revision"]
LABELS = ["Disabled", "Record only", "Recall", "Recall + revision"]
COLORS = ["#616975", "#a5adb3", "#007f79", "#b74e22"]
SCENARIOS = ["return", "moved-food"]
NAMES = ["A/B/A return", "Moved food"]
plt.rcParams.update(
    {"figure.dpi": 140, "font.size": 10, "axes.spines.top": False, "axes.spines.right": False}
)


def rows(file):
    with (ROOT / file).open() as f:
        return list(csv.DictReader(f))


def save(fig, name):
    fig.tight_layout()
    fig.savefig(ROOT / name, bbox_inches="tight")
    plt.close(fig)


phases = rows("phase-metrics.csv")
fig, axs = plt.subplots(1, 2, figsize=(9, 3.8), sharey=True)
for ax, s, title in zip(axs, SCENARIOS, NAMES):
    for arm, label, color in zip(ARMS, LABELS, COLORS):
        vals = sorted(
            int(r["meals"])
            for r in phases
            if r["scenario"] == s and r["arm"] == arm and r["phase"] == "experienced"
        )
        style = "--" if arm == "record" else "-"
        ax.step(
            vals,
            np.arange(1, len(vals) + 1) / len(vals),
            where="post",
            label=label,
            color=color,
            linestyle=style,
            alpha=0.85,
        )
    ax.set(title=title, xlabel="Meals in 256 experienced actions", ylim=(0, 1.03))
axs[0].set_ylabel("Cumulative fraction of paired seeds")
axs[1].legend(frameon=False, fontsize=8)
save(fig, "meal-distributions.png")
gate = json.loads((ROOT / "evaluator.json").read_text())
fig, axs = plt.subplots(2, 2, figsize=(9, 6.5), sharey=True)
for i, s in enumerate(SCENARIOS):
    for j, (contrast, label) in enumerate(
        (("recall_vs_disabled", "Recall vs disabled"), ("revision_vs_recall", "Revision vs recall"))
    ):
        ax = axs[i, j]
        data = gate["contrasts"][s][contrast]
        values = np.array(sorted(p["meal_difference"] for p in data["pairs"]))
        ax.bar(
            range(1, len(values) + 1),
            values,
            width=1,
            color=np.where(values < 0, "#ae4b2a", "#00796e"),
        )
        ax.axhline(0, linewidth=0.6, color="#393f46")
        ax.set_title(NAMES[i] + " · " + label, fontsize=10)
        if j == 0:
            ax.set_ylabel("Paired difference in meal gains")
        if i == 1:
            ax.set_xlabel("Seeds ordered by paired difference")
save(fig, "paired-effects.png")
totals = rows("summaries.csv")
fig, axs = plt.subplots(1, 2, figsize=(9, 3.8), sharey=True)
for ax, s, title in zip(axs, SCENARIOS, NAMES):
    for j, arm in enumerate(["recall", "revision"]):
        r = next(
            x
            for x in totals
            if x["scenario"] == s and x["arm"] == arm and x["role"] == "experienced"
        )
        for k, g in enumerate(["changed", "other"]):
            n = int(r[g + "_windows"])
            rate = 100 * int(r[g + "_windows_with_meal"]) / n if n else np.nan
            x = j + (-0.18 if k == 0 else 0.18)
            if n:
                ax.bar(
                    x,
                    rate,
                    width=0.32,
                    color=["#007f79", "#9aa4af"][k],
                    label=["Memory changed action", "Other actions"][k] if j == 0 else None,
                )
            else:
                ax.text(x, 0, "n=0", fontsize=8, ha="center")
    ax.set_title(title)
    ax.set_xticks([0, 1], ["Recall", "Recall + revision"])
axs[0].set_ylabel("Meal in next 8 actions (% of windows)")
axs[1].legend(frameon=False, fontsize=8)
save(fig, "decision-outcomes.png")
curves = rows("meal-curves.csv")
fig, axs = plt.subplots(1, 2, figsize=(9, 3.8), sharey=True)
for ax, s, title in zip(axs, SCENARIOS, NAMES):
    for phase, style in [("experienced", "-"), ("fresh", "--")]:
        for arm, color in zip(["disabled", "recall"], [COLORS[0], COLORS[2]]):
            rr = [
                r for r in curves if r["scenario"] == s and r["arm"] == arm and r["phase"] == phase
            ]
            ax.plot(
                [int(r["step"]) for r in rr],
                [float(r["mean_cumulative_meals"]) for r in rr],
                style,
                color=color,
                label=f"{arm}, {phase}",
            )
    ax.set(title=title, xlabel="Action since evaluation started")
axs[0].set_ylabel("Mean cumulative meals per seed")
axs[1].legend(frameon=False, fontsize=8)
save(fig, "meal-trajectories.png")
