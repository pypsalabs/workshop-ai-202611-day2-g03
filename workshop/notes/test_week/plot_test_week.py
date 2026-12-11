"""Predicted day-ahead price and TSO curtailment for the test week 15-21 September 2025.

Model output only (workshop/submission/2025-09-15.csv and the predictions.csv of the
test week). No observed data of the test week is read.
Run from the repo root: pixi run python workshop/notes/test_week/plot_test_week.py
"""

import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

OUT = ROOT / "workshop/notes/test_week"
pred = pd.read_csv(
    ROOT / "results/de-backcast-2025-nordic/backcast/weeks/2025-09-15/predictions.csv"
)
pred["time_local"] = pd.to_datetime(pred["time_local"])
pred = pred.set_index("time_local")
sub = pd.read_csv(ROOT / "workshop/submission/2025-09-15.csv")
assert len(sub) == 168 and (sub.price_eur_mwh.values.round(3) == pred.price_model.values.round(3)).all()

daily = pred[["curtailment_model"]].groupby(pred.index.normalize()).sum() / 1e3  # GWh per local day

st.use()
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(5.6, 5.0), height_ratios=[1.4, 1])

ax1.step(pred.index, pred.price_model, where="post", color="#0072B2", lw=1.3)
ax1.axhline(0, color="#aaaaaa", lw=0.6)
ax1.set_title("Predicted day-ahead price, DE-LU, 15-21 Sep 2025, EUR/MWh", loc="left")
ax1.xaxis.set_major_locator(mdates.DayLocator())
ax1.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
ax1.set_xlim(pred.index[0], pred.index[-1] + pd.Timedelta("1h"))
ax1.text(
    0.0, -0.22,
    f"mean {pred.price_model.mean():.1f}, min {pred.price_model.min():.1f}, "
    f"max {pred.price_model.max():.1f}; {(pred.price_model < 0).sum()} negative hours; local time (CEST)",
    transform=ax1.transAxes, color="#aaaaaa", fontsize=7.5,
)

x = range(len(daily))
st.bars(ax2, x, daily.curtailment_model.values, color="#0072B2")
ax2.set_ylim(0, daily.curtailment_model.max() * 1.2)
ax2.set_xticks(list(x), daily.index.strftime("%a %d"))
ax2.set_title(
    f"Predicted TSO curtailment of wind and solar, daily, GWh "
    f"(week {daily.curtailment_model.sum():.0f})",
    loc="left",
)

for ext, kw in [("png", {"dpi": 300}), ("pdf", {})]:
    fig.savefig(OUT / f"test_week_prediction.{ext}", **kw)
print(daily.round(1))
