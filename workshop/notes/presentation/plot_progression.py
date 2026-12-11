"""Score progression of the adopted steps (values from workshop/notes/scores.md), training weeks only."""
import sys
from pathlib import Path
import matplotlib.pyplot as plt

sys.path.insert(0, str(next(p for p in [Path.cwd(), *Path.cwd().parents]
                            if (p / "workshop/plotstyle").is_dir()) / "workshop/plotstyle"))
import studystyle as st

steps = ["0", "1", "2", "3n", "4n", "5a", "5b", "5c", "5f", "6b", "4.5", "4.5+7a", "+6d"]
price = {"Jan": [22.2, 25.6, 29.0, 27.6, 24.3, 24.2, 22.5, 23.0, 17.1, 17.1, 17.1, 17.1, 17.3],
         "Jun": [18.7, 19.4, 18.7, 23.1, 26.8, 25.4, 24.9, 20.6, 19.6, 20.0, 20.0, 19.9, 20.0]}
curt = {"Jan": [20.4, 40.8, 38.9, 45.8, 45.4, 45.3, 45.3, 45.3, 33.9, 33.7, 5.3, 5.3, 5.3],
        "Jun": [72.5, 42.0, 42.3, 28.7, 28.3, 29.8, 18.3, 20.0, 18.7, 18.9, 16.3, 15.9, 16.1]}
colors = {"Jan": "#0072B2", "Jun": "#D55E00"}
labels = {"Jan": "6-12 Jan", "Jun": "23-29 Jun"}

st.use()
fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
x = range(len(steps))
for ax, data, title in [(axes[0], price, "Day-ahead price DE-LU, MAE, EUR/MWh"),
                        (axes[1], curt, "TSO curtailment, daily MAE, GWh/day")]:
    for wk, y in data.items():
        st.line(ax, x, y, colors[wk], label=labels[wk])
    ax.set_xticks(list(x), steps)
    ax.set_ylim(bottom=0)
    ax.set_title(title, loc="left")
fig.suptitle("Scores of the adopted steps, training weeks 2025", x=0.01, ha="left", fontweight="bold")
out = Path(__file__).with_name("score_progression.png")
fig.savefig(out, dpi=300)
print(out)
