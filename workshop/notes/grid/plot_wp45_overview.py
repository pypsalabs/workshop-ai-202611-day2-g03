"""Comparison figures: 5f/6b reference, 4.5 zones+RES cost, 7a EEG bids, combined 4.5+7a.

Read-only on results. Training weeks only. Run from the wp45 worktree:
    pixi run python workshop/notes/grid/plot_wp45_overview.py
"""

import datetime as dt
import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT = Path(__file__).parent
sys.path.insert(0, "/home/coder/pypsa-eur/workshop/plotstyle")
import studystyle as st  # noqa: E402

st.use()

WEEKS = ["2025-01-06", "2025-06-23"]
WEEK_LABEL = {"2025-01-06": "6-12 January", "2025-06-23": "23-29 June"}
TAIL = "results/de-backcast-2025-nordic/backcast/weeks"
VARIANTS = {
    "5f/6b reference": Path("/home/coder/agents/lines") / TAIL,
    "4.5 zones+RES cost": Path("/home/coder/agents/wp45") / TAIL,
    "7a EEG bids": Path("/home/coder/agents/negbids") / TAIL,
    "combined 4.5+7a": Path("/home/coder/pypsa-eur") / TAIL,
}
COLORS = {
    "5f/6b reference": st.NEUTRAL,
    "4.5 zones+RES cost": "#0072B2",
    "7a EEG bids": "#E69F00",
    "combined 4.5+7a": "#009E73",
}
OBS_DIR = Path("/home/coder/pypsa-eur/data/backcast/observed")
TZ = "Europe/Berlin"

# combined run only when freshly finished (both metrics after 13:29 today)
cutoff = dt.datetime.combine(dt.date.today(), dt.time(13, 29)).timestamp()
comb = VARIANTS["combined 4.5+7a"]
if not all((comb / w / "metrics.csv").stat().st_mtime > cutoff for w in WEEKS):
    print("combined run not ready - left out")
    VARIANTS.pop("combined 4.5+7a")

pred = {(v, w): pd.read_csv(p / w / "predictions.csv", index_col="time_utc", parse_dates=True)
        for v, p in VARIANTS.items() for w in WEEKS}
metrics = pd.DataFrame({v: pd.concat([pd.read_csv(p / w / "metrics.csv") for w in WEEKS]).set_index("week")
                        .stack() for v, p in VARIANTS.items()}).T
obs = {w: pd.read_csv(OBS_DIR / f"{w}.csv", index_col="time_utc", parse_dates=True) for w in WEEKS}


def daily(s):
    s = s.dropna()
    return s.groupby(s.index.tz_localize("UTC").tz_convert(TZ).date).sum() / 1e3


# ---- 1 daily curtailment --------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
for ax, w in zip(axes, WEEKS):
    idx = pred[(next(iter(VARIANTS)), w)].index
    od = daily(obs[w].curtailment_mw.reindex(idx))
    x = np.arange(len(od))
    n = len(VARIANTS) + 1
    width = 0.8 / n
    ax.bar(x - 0.4 + width / 2, od.values, width, color="#222222")
    for i, v in enumerate(VARIANTS, start=1):
        ax.bar(x - 0.4 + width * (i + 0.5), daily(pred[(v, w)].curtailment_model).values, width, color=COLORS[v])
    ax.set_xticks(x, [d.strftime("%a %d") for d in od.index])
    ax.set_title(WEEK_LABEL[w] + " 2025", loc="left", fontsize=9, fontweight="normal")
st.legend_squares(axes[1], [("#222222", "observed")] + [(COLORS[v], v) for v in VARIANTS], loc="upper right")
fig.suptitle("TSO-ordered wind and solar curtailment in Germany, per day, GWh", x=0.01, ha="left", fontweight="bold")
fig.savefig(OUT / "wp45_overview_curtailment_daily.png", dpi=300)

# ---- 2 hourly curtailment --------------------------------------------------
hv = [v for v in ["5f/6b reference", "4.5 zones+RES cost", "combined 4.5+7a"] if v in VARIANTS]
fig, axes = plt.subplots(2, 1, figsize=(11, 6))
for ax, w in zip(axes, WEEKS):
    idx = pred[(hv[0], w)].index
    ax.plot(idx, obs[w].curtailment_mw.reindex(idx) / 1e3, color="#222222", lw=1.6, label="observed")
    for v in hv:
        ax.plot(idx, pred[(v, w)].curtailment_model / 1e3, color=COLORS[v], lw=1.1, label=v)
    ax.set_title(WEEK_LABEL[w] + " 2025 (UTC)", loc="left", fontsize=9, fontweight="normal")
    ax.set_ylim(bottom=0)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
st.legend_squares(axes[0], [("#222222", "observed")] + [(COLORS[v], v) for v in hv], loc="upper right")
fig.suptitle("TSO-ordered wind and solar curtailment in Germany, hourly, GW", x=0.01, ha="left", fontweight="bold")
fig.savefig(OUT / "wp45_overview_curtailment_hourly.png", dpi=300)

# ---- 3 scores ----------------------------------------------------------------
panels = [(w, m) for m in ["price_mae", "curtailment_daily_mae_gwh"] for w in WEEKS]
names = {"price_mae": "Price MAE, EUR/MWh", "curtailment_daily_mae_gwh": "Curtailment daily MAE, GWh"}
fig, axes = plt.subplots(1, 4, figsize=(11, 3.6), layout="constrained")
for ax, (w, m) in zip(axes, panels):
    vals = metrics[(w, m)].astype(float)
    st.bars(ax, range(len(vals)), vals.values, color=[COLORS[v] for v in vals.index], fmt="{:,.1f}")
    ax.set_xticks(range(len(vals)), [""] * len(vals))
    ax.set_title(f"{names[m]}\n{WEEK_LABEL[w]}", loc="left", fontsize=9, fontweight="normal")
leg = st.legend_squares(axes[0], [(COLORS[v], v) for v in VARIANTS])
fig.legend(handles=leg.legend_handles, loc="outside lower center", ncol=len(VARIANTS), frameon=False,
           handlelength=0.9, handleheight=0.9)
leg.remove()
fig.suptitle("Scores of the training weeks per variant (lower is better)", x=0.01, ha="left", fontweight="bold")
fig.savefig(OUT / "wp45_overview_scores.png", dpi=300)

metrics.to_csv(OUT / "wp45_overview_scores.csv")
print(metrics.loc[:, [(w, m) for w in WEEKS for m in ["price_mae", "curtailment_daily_mae_gwh",
                                                       "curtailment_model_gwh", "curtailment_observed_gwh"]]].T)

# ---- 4 grid-run minus market-run curtailment by carrier ----------------------
import pypsa  # noqa: E402

CARRIERS = ["onwind", "offwind-ac", "offwind-dc", "offwind-float", "solar", "solar-hsat"]


def curt_by_carrier(n, sns):
    g = n.generators
    gens = g.index[g.carrier.isin(CARRIERS) & (g.bus.map(n.buses.country) == "DE")]
    avail = n.get_switchable_as_dense("Generator", "p_max_pu")[gens] * g.p_nom[gens]
    c = (avail - n.generators_t.p[gens]).clip(lower=0).loc[sns]
    return c.T.groupby(g.carrier[gens]).sum().T  # MW per carrier, hourly


rows = {}
for v, p in VARIANTS.items():
    for w in WEEKS:
        sns = pred[(v, w)].index
        cg = curt_by_carrier(pypsa.Network(p / w / "solved_grid.nc"), sns)
        cm = curt_by_carrier(pypsa.Network(p / w / "solved_market.nc"), sns).reindex(columns=cg.columns, fill_value=0)
        rows[(w, v)] = (cg - cm).sum() / 1e3  # GWh, net per carrier
byc = st.by_group(pd.DataFrame(rows).fillna(0)).T
byc.to_csv(OUT / "wp45_curtailment_by_carrier.csv")
print(byc.round(1))

fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True, layout="constrained")
for ax, w in zip(axes, WEEKS):
    parts = byc.loc[w]
    x = np.arange(len(parts))
    wd = 0.8 / len(parts.columns)
    for j, g in enumerate(parts.columns):
        xs = x - 0.4 + wd * (j + 0.5)
        ax.bar(xs, parts[g].values, wd, color=st.GROUPS[g])
        for xi, val in zip(xs, parts[g].values):
            ax.text(xi, val, f"{val:,.0f}", ha="center", va="bottom" if val >= 0 else "top", fontsize=7.5, color="#222222")
    ax.axhline(0, color="#222222", lw=0.8)
    ax.set_xticks(x, parts.index)
    ax.set_title(f"{WEEK_LABEL[w]} 2025, observed {metrics.loc[next(iter(VARIANTS)), (w, 'curtailment_observed_gwh')]:.0f} GWh",
                 loc="left", fontsize=9, fontweight="normal")
st.legend_squares(axes[1], [(st.GROUPS[g], g) for g in byc.columns[::-1]], loc="upper right")
fig.suptitle("Grid-run minus market-run curtailment in Germany by technology, GWh per week\n(signed: below zero = the market run curtails more than the grid run)",
             x=0.01, ha="left", fontweight="bold")
fig.savefig(OUT / "wp45_curtailment_by_carrier.png", dpi=300)
