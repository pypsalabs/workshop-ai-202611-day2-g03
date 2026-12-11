"""Experiments 5d and 5e against the reference 5c: mean day-ahead price by hour of day, both training weeks.
Reads results/ (must hold 5c) and workshop/notes/steps/<experiment>/predictions_<week>.csv.
Writes workshop/notes/steps/experiments_5d_5e.png.
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

STEPS = ROOT / "workshop/notes/steps"
RES = ROOT / "results/de-backcast-2025-nordic/backcast/weeks"
WEEKS = {"2025-01-06": "6 to 12 January", "2025-06-23": "23 to 29 June"}
EXP = [("5d-reservoir-budget", "5d reservoir budget", st.BLUE), ("5e-core-border-limits", "5e Core border limits", "#E69F00")]

st.use()
fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
mae = lambda p: (p.price_model - p.price_observed).abs().mean()  # noqa: E731
for ax, (week, name) in zip(axes, WEEKS.items()):
    ref = pd.read_csv(RES / f"{week}/predictions.csv", parse_dates=["time_local"])
    h = ref.time_local.dt.hour
    obs = ref.groupby(h).price_observed.mean()
    items = [(st.TEXT, "observed")]
    st.line(ax, obs.index, obs.values, st.TEXT)
    a = ref.groupby(h).price_model.mean()
    st.line(ax, a.index, a.values, st.NEUTRAL)
    items.append((st.NEUTRAL, f"5c reference ({mae(ref):.1f})"))
    for d, label, col in EXP:
        e = pd.read_csv(STEPS / d / f"predictions_{week}.csv", parse_dates=["time_local"])
        b = e.groupby(e.time_local.dt.hour).price_model.mean()
        st.line(ax, b.index, b.values, col)
        items.append((col, f"{label} ({mae(e):.1f})"))
    ax.set_xticks(range(0, 24, 3))
    ax.set_xlabel("hour of day, local time  (price MAE in brackets)")
    ax.set_xlim(-0.5, 23.5)
    st.legend_squares(ax, items, loc="lower right" if week.endswith("06") else "upper center", fontsize=7.5)
    ax.set_title(f"{name} 2025: mean day-ahead price by hour, EUR/MWh", loc="left")
fig.savefig(STEPS / "experiments_5d_5e.png", dpi=300)
print("wrote", STEPS / "experiments_5d_5e.png")
