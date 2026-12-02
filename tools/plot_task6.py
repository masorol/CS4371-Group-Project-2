"""Bar chart of the Task 6 month scores, top 3 highlighted.
Reads outputs/t6_best_months.csv and saves docs/figures/task6_best_months.png."""
import calendar
import os

import matplotlib
matplotlib.use("Agg")  # save to a file, no window needed
import matplotlib.pyplot as plt
import pandas as pd

CSV_PATH = os.path.join("outputs", "t6_best_months.csv")
OUT_PATH = os.path.join("docs", "figures", "task6_best_months.png")

HIGHLIGHT = "#257de0"   # top 3
MUTED = "#cfcfcf"       # other months
TEXT = "#191919"
TEXT_LIGHT = "#666666"

df = pd.read_csv(CSV_PATH).sort_values("Month")  # calendar order, Jan to Dec
labels = [calendar.month_abbr[m] for m in df["Month"]]
top3 = df.nsmallest(3, "rank").set_index("Month")["rank"].to_dict()

fig, ax = plt.subplots(figsize=(9, 4.6), dpi=200)
colors = [HIGHLIGHT if m in top3 else MUTED for m in df["Month"]]
bars = ax.bar(labels, df["score"], width=0.78, color=colors, edgecolor="white")

for bar, month, score, temp in zip(bars, df["Month"], df["score"], df["avg_temp_f"]):
	x = bar.get_x() + bar.get_width() / 2
	if month in top3:
		ax.text(x, score + 0.012, f"#{top3[month]}\n{score:.3f}",
				ha="center", va="bottom", fontsize=10, color=TEXT, fontweight="bold")
	ax.text(x, 0.012, f"{round(temp)}°F", ha="center", va="bottom", fontsize=8.5,
			color="white" if month in top3 else TEXT_LIGHT,
			fontweight="bold" if month in top3 else "normal")

ax.set_ylim(0, 0.82)
ax.set_ylabel("Score (0.6 × comfort + 0.4 × low-incident)", color=TEXT_LIGHT, fontsize=10)
ax.set_title("Task 6: Best month to visit New York City", loc="left",
			 fontsize=14, color=TEXT, fontweight="bold", pad=24)
ax.text(0, 1.03, "Score by month; top 3 highlighted. Average temperature (2020-2024) at the base of each bar.",
		transform=ax.transAxes, fontsize=9.5, color=TEXT_LIGHT)
for side in ["top", "right", "left"]:
	ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color("#bdbdbd")
ax.tick_params(colors=TEXT_LIGHT, length=0)
ax.yaxis.grid(True, color="#ececec", linewidth=0.8)
ax.set_axisbelow(True)
fig.text(0.01, 0.01, "Sources: city_temperature.csv (Homework 2/4); Task 1 parquet, reported incidents 2022-2024.",
		 fontsize=8, color=TEXT_LIGHT)

fig.tight_layout(rect=(0, 0.03, 1, 1))
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
fig.savefig(OUT_PATH, facecolor="white")
print(f"Saved {OUT_PATH}")