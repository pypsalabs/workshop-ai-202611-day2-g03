"""Step 5d (reservoir weekly release budget, not adopted): mean day-ahead price by hour of day,
observed vs reference 5c vs 5d. Writes price_by_hour.png next to this file.

usage: pixi run python workshop/notes/steps/5d-reservoir-budget/plot.py  (with results of 5c in results/)
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

HERE = Path(__file__).parent
RES = ROOT / "results/de-backcast-2025-nordic/backcast/weeks"
WEEKS = {"2025-01-06": "6 to 12 January", "2025-06-23": "23 to 29 June"}

st.use()
fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
for ax, (week, name) in zip(axes, WEEKS.items()):
    ref = pd.read_csv(RES / f"{week}/predictions.csv", parse_dates=["time_local"])
    exp = pd.read_csv(HERE / f"predictions_{week}.csv", parse_dates=["time_local"])
    h = ref.time_local.dt.hour
    obs = ref.groupby(h).price_observed.mean()
    a = ref.groupby(h).price_model.mean()
    b = exp.groupby(exp.time_local.dt.hour).price_model.mean()
    mae = lambda p: (p.price_model - p.price_observed).abs().mean()  # noqa: E731
    st.line(ax, obs.index, obs.values, st.TEXT, label="observed")
    st.line(ax, a.index, a.values, st.NEUTRAL, label=f"5c (MAE {mae(ref):.1f})")
    st.line(ax, b.index, b.values, st.BLUE, label=f"5d budget (MAE {mae(exp):.1f})")
    ax.set_xticks(range(0, 24, 3))
    ax.set_xlabel("hour of day, local time")
    ax.set_xlim(0, 30)
    ax.set_title(f"{name} 2025: mean day-ahead price by hour, EUR/MWh", loc="left")
fig.savefig(HERE / "price_by_hour.png", dpi=300)
print("wrote", HERE / "price_by_hour.png")
