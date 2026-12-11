"""WP4.5 prototype: daily TSO curtailment, observed vs reference grid run vs the keep-market-trade variants.

Reads the per-variant solved grid networks in workshop/notes/grid/proto/<run>/<mode>/ and the reference
results of <run>. Writes workshop/notes/grid/wp45.png.

usage: pixi run python workshop/notes/grid/plot_wp45.py [run]
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
sys.path.insert(0, str(ROOT))
import studystyle as st  # noqa: E402
from scripts.backcast.compute_metrics import curtailment  # noqa: E402

RUN = sys.argv[1] if len(sys.argv) > 1 else "de-backcast-2025-nordic"
RES = ROOT / f"results/{RUN}/backcast/weeks"
PROTO = ROOT / f"workshop/notes/grid/proto/{RUN}"
WEEKS = {"2025-01-06": "6 to 12 January", "2025-06-23": "23 to 29 June"}
MODES = [("border", "flow fixed per border", "#9e9e9e"), ("net", "DE-LU net position fixed", "#56B4E9"),
         ("zones", "every zone keeps its position", st.BLUE)]
# usage: plot_wp45.py [run] [label of the reference] [mode ...]  (modes must be solved on the current results)
REF_LABEL = sys.argv[2] if len(sys.argv) > 2 else "reference 4n"
if len(sys.argv) > 3:
    MODES = [(m, f"every zone keeps its position ({m})", st.BLUE) for m in sys.argv[3:]]
OUT = "wp45.png" if len(sys.argv) <= 3 else f"wp45_{'_'.join(sys.argv[3:])}.png"
CARR = ["onwind", "offwind-ac", "offwind-dc", "offwind-float", "solar", "solar-hsat"]  # as in config

st.use()
fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
for ax, (week, name) in zip(axes, WEEKS.items()):
    pred = pd.read_csv(RES / f"{week}/predictions.csv", parse_dates=["time_utc"], index_col="time_utc")
    sns = pred.index.tz_localize(None) if pred.index.tz is not None else pred.index
    day = pd.Index(sns).tz_localize("UTC").tz_convert("Europe/Berlin").date
    market = pypsa.Network(RES / f"{week}/solved_market.nc")
    carr = CARR
    cm = curtailment(market, "DE", carr)
    series = {"observed": (pred.curtailment_observed.values, st.TEXT),
              REF_LABEL: (pred.curtailment_model.values, st.NEUTRAL)}
    for mode, label, col in MODES:
        f = PROTO / mode / f"solved_grid_{week}.nc"
        if f.exists():
            g = pypsa.Network(f)
            series[label] = ((curtailment(g, "DE", carr) - cm).clip(lower=0).reindex(sns).values, col)
    days = sorted(set(day))
    w = 0.8 / len(series)
    for k, (label, (vals, col)) in enumerate(series.items()):
        d = pd.Series(vals, index=day).groupby(level=0).sum().reindex(days) / 1e3
        ax.bar(np.arange(len(days)) + (k - (len(series) - 1) / 2) * w, d.values, w, color=col,
               label=f"{label} ({d.sum():,.0f})")
    ax.set_xticks(range(len(days)), [pd.Timestamp(d).strftime("%a %d") for d in days])
    ax.set_title(f"{name} 2025: TSO curtailment in Germany, GWh per day", loc="left")
    ax.legend(frameon=False, fontsize=7.5, loc="upper right", title="week total GWh", title_fontsize=7.5)
fig.savefig(ROOT / f"workshop/notes/grid/{OUT}", dpi=300)
print("wrote", OUT)
