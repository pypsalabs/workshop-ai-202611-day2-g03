"""Figures for steps 4.5a + 4.5b (zones + TSO calculatory price for German RES in the grid run).

Inputs: results/<run>/backcast/weeks/<week>/{predictions.csv,solved_grid.nc,solved_market.nc} of this worktree
(4.5a + 4.5b) and the reference predictions of the main checkout (step 5f, within noise of 6b).
Writes workshop/notes/grid/wp45b_curtailment.png, wp45b_by_carrier_hour.png, wp45b_redispatch.png.

usage: pixi run python workshop/notes/grid/plot_wp45b.py [run] [reference results dir]
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

RUN = sys.argv[1] if len(sys.argv) > 1 else "de-backcast-2025-nordic"
RES = ROOT / f"results/{RUN}/backcast/weeks"
REF = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.home() / f"pypsa-eur/results/{RUN}/backcast/weeks"
OUT = ROOT / "workshop/notes/grid"
WEEKS = {"2025-01-06": "6 to 12 January", "2025-06-23": "23 to 29 June"}
CARR = ["onwind", "offwind-ac", "offwind-dc", "offwind-float", "solar", "solar-hsat"]
TZ = "Europe/Berlin"
RES_GROUPS = ["Onshore wind", "Offshore wind", "Solar"]
st.use()


def pred(d, week):
    p = pd.read_csv(d / f"{week}/predictions.csv", parse_dates=["time_utc"], index_col="time_utc")
    p.index = (p.index.tz_localize("UTC") if p.index.tz is None else p.index).tz_convert(TZ)
    return p


def curt_by_carrier(n, sns):
    g = n.generators.index[n.generators.carrier.isin(CARR) & (n.generators.bus.map(n.buses.country) == "DE")]
    av = n.get_switchable_as_dense("Generator", "p_max_pu")[g] * n.generators.p_nom[g]
    c = (av - n.generators_t.p[g]).clip(lower=0).loc[sns]
    return st.by_group(c.T.groupby(n.generators.carrier[g]).sum().T, axis=1).reindex(columns=RES_GROUPS).fillna(0)


def de_output(n, sns):
    c = n.buses.country
    g = n.generators.index[(n.generators.bus.map(c) == "DE") & (n.generators.carrier != "load shedding")]
    s = n.generators_t.p[g].loc[sns].sum().groupby(n.generators.carrier[g]).sum()
    su = n.storage_units.index[n.storage_units.bus.map(c) == "DE"]
    s = pd.concat([s, n.storage_units_t.p[su].loc[sns].sum().groupby(n.storage_units.carrier[su]).sum()])
    return st.by_group(s.groupby(level=0).sum()) / 1e3


# (1) hourly + daily curtailment
fig, axes = plt.subplots(2, 2, figsize=(11, 6.4), gridspec_kw={"width_ratios": [2.2, 1]})
fig3, ax3 = plt.subplots(2, 2, figsize=(11, 6.4))
fig6, ax6 = plt.subplots(1, 2, figsize=(11, 3.6))
for k, (week, name) in enumerate(WEEKS.items()):
    p, r = pred(RES, week), pred(REF, week)
    series = [("observed", p.curtailment_observed, st.TEXT), ("reference 5f/6b", r.curtailment_model, st.NEUTRAL),
              ("4.5a zones + 4.5b", p.curtailment_model, st.BLUE)]
    ax = axes[k, 0]
    for label, s, col in series:
        ax.step(s.index, s / 1e3, where="post", color=col, lw=1.5 if label == "observed" else 1.2, label=label)
    ax.set_title(f"{name} 2025: TSO curtailment in Germany, GW", loc="left", fontsize=9)
    ax.legend(frameon=False, fontsize=7.5, loc="upper right")
    ax = axes[k, 1]
    days = sorted(set(p.index.date))
    for j, (label, s, col) in enumerate(series):
        d = s.groupby(s.index.date).sum().reindex(days) / 1e3
        ax.bar(np.arange(len(days)) + (j - 1) * 0.27, d.values, 0.27, color=col, linewidth=0,
               label=f"{label} ({d.sum():,.0f})")
    ax.set_xticks(range(len(days)), [pd.Timestamp(d).strftime("%a") for d in days])
    ax.set_title("GWh per day (week total)", loc="left", fontsize=9)
    ax.legend(frameon=False, fontsize=7, loc="upper right")

    # (2) by carrier and hour of day, full model
    grid, market = pypsa.Network(RES / f"{week}/solved_grid.nc"), pypsa.Network(RES / f"{week}/solved_market.nc")
    sns = p.index.tz_convert("UTC").tz_localize(None)
    d = curt_by_carrier(grid, sns) - curt_by_carrier(market, sns)
    ax = ax3[0, k]
    tot = d.sum() / 1e3
    st.bars(ax, range(3), tot.values, color=[st.GROUPS[g] for g in RES_GROUPS])
    ax.axhline(0, color=st.TEXT, lw=0.6)
    ax.set_xticks(range(3), RES_GROUPS)
    ax.set_title(f"{name}: grid minus market curtailment by technology, GWh", loc="left", fontsize=9)
    ax = ax3[1, k]
    hod = d.groupby(p.index.hour).mean() / 1e3
    ax.stackplot(hod.index, *[hod[g].clip(lower=0).values for g in RES_GROUPS],
                 colors=[st.GROUPS[g] for g in RES_GROUPS], linewidth=0, labels=RES_GROUPS)
    ax.plot(hod.index, p.curtailment_observed.groupby(p.index.hour).mean() / 1e3, color=st.TEXT, lw=1.5,
            label="observed")
    ax.plot(hod.index, r.curtailment_model.groupby(r.index.hour).mean() / 1e3, color=st.NEUTRAL, lw=1.4,
            label="reference 5f/6b")
    ax.set_xticks(range(0, 24, 3))
    ax.set_title(f"{name}: by hour of day (local), mean GW", loc="left", fontsize=9)
    ax.legend(frameon=False, fontsize=7, loc="upper left")

    # (3) redispatch by technology
    dd = de_output(grid, sns).sub(de_output(market, sns), fill_value=0)
    dd = dd[dd.abs() > 0.5]
    ax = ax6[k]
    st.bars(ax, range(len(dd)), dd.values, color=[st.GROUPS.get(g, st.NEUTRAL) for g in dd.index])
    ax.axhline(0, color=st.TEXT, lw=0.6)
    ax.set_xticks(range(len(dd)), dd.index, rotation=30, ha="right", fontsize=7.5)
    ax.set_title(f"{name}: German output, grid minus market run, GWh", loc="left", fontsize=9)
fig.savefig(OUT / "wp45b_curtailment.png", dpi=300)
fig3.savefig(OUT / "wp45b_by_carrier_hour.png", dpi=300)
fig6.savefig(OUT / "wp45b_redispatch.png", dpi=300)
print("figures written")
