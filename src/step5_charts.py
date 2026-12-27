"""Step 5: charts for the README and the report, drawn from results.json."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from common import FIGURES, RESULTS

BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
                     "font.size": 11, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED,
                     "ytick.color": MUTED, "axes.edgecolor": "#bbbbbb", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titlelocation": "left", "axes.titlesize": 12.5,
                     "axes.titleweight": "bold", "axes.titlepad": 12})


def save(fig, name):
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / name, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def missed_by_lateness(r):
    rows = [s for s in r["portfolio"]["segments"] if s["segment_type"] == "months_late"]
    fig, ax = plt.subplots(figsize=(6.6, 3.5))
    v = [100 * s["missed_rate"] for s in rows]
    ax.bar(range(len(v)), v, width=0.6, color=BLUE)
    for i, val in enumerate(v):
        ax.text(i, val + 1.5, f"{val:.0f}%", ha="center", color=INK)
    ax.set_xticks(range(len(v)), [f"{s['segment']}\n(n={s['clients']:,})" for s in rows])
    ax.set(ylim=(0, 90), xlabel="Months late in September", ylabel="Missed payment in October, %",
           title="Two months late is the turning point")
    ax.tick_params(length=0)
    save(fig, "1_missed_by_lateness.png")


def roll_rates(r):
    m = r["portfolio"]["roll_matrix"]
    names = list(m)
    a = np.array([[m[i][j] for j in names] for i in names]) * 100
    fig, ax = plt.subplots(figsize=(6.6, 3.7))
    ax.imshow(a, cmap=LinearSegmentedColormap.from_list("b", ["#ffffff", BLUE]), vmin=0, vmax=100, aspect="auto")
    for i in range(4):
        for j in range(4):
            ax.text(j, i, "<1%" if 0 < a[i, j] < 1 else f"{a[i, j]:.0f}%", ha="center", va="center",
                    color="white" if a[i, j] > 80 else INK)
    ax.set_xticks(range(4), names)
    ax.set_yticks(range(4), names)
    ax.set(xlabel="One month later", ylabel="This month", title="At 3 months late, one in four moves to 4+ months")
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    save(fig, "2_roll_rates.png")


def score_bands(r):
    b = r["scorecard"]["bands"]
    x = [t["band"] for t in b]
    fig, ax = plt.subplots(figsize=(6.6, 3.5))
    ax.bar(x, [100 * t["actual"] for t in b], width=0.6, color=BLUE, label="Actual")
    ax.scatter(x, [100 * t["predicted"] for t in b], s=55, color=ORANGE, edgecolor="white", linewidth=1.5,
               zorder=3, label="Predicted")
    ax.set_xticks(x, ["1\nriskiest"] + [str(i) for i in x[1:-1]] + ["10\nsafest"])
    ax.set(xlabel="Score band, 10% of test clients each", ylabel="Missed payment, %",
           title="Predicted rates match actual rates on unseen clients")
    ax.tick_params(length=0)
    ax.legend(frameon=False)
    save(fig, "3_score_bands.png")


def provision(r):
    b = r["provision"]["by_bucket"]
    names = list(b)
    fig, ax = plt.subplots(figsize=(6.6, 3.5))
    x = np.arange(4)
    for off, key, color, label in ((-0.2, "rule", BLUE, "Vietnamese rule"), (0.2, "el", ORANGE, "12-month expected loss")):
        v = [b[n][key] / 1e6 for n in names]
        ax.bar(x + off, v, width=0.36, color=color, label=label)
        for i, val in enumerate(v):
            ax.text(i + off, val + 0.5, f"{val:.1f}", ha="center", color=INK, fontsize=10)
    ax.set_xticks(x, names)
    ax.set(ylim=(0, 34), ylabel="NT$ million", title="The largest gap is on accounts that are still on time")
    ax.tick_params(length=0)
    ax.legend(frameon=False)
    save(fig, "4_provision.png")


def main():
    r = json.loads(RESULTS.read_text())
    for draw in (missed_by_lateness, roll_rates, score_bands, provision):
        draw(r)
    print("step 5: charts saved")


if __name__ == "__main__":
    main()
