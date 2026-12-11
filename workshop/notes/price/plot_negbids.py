"""Figures for step 7a (EEG bidding of German wind and solar), reference 6b vs 7a.

Usage: python workshop/notes/price/plot_negbids.py <ref_dir> <new_dir>
Each dir holds weeks/<monday>/{predictions.csv, solved_market.nc, solved_grid.nc} (copies of
results/de-backcast-2025-nordic/backcast). Writes PNGs into workshop/notes/price/negbids/.
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
sys.path.insert(0, str(ROOT / "workshop"))
import studystyle as st  # noqa: E402

st.use()
REF, NEW = Path(sys.argv[1]), Path(sys.argv[2])
OUT = ROOT / "workshop/notes/price/negbids"
OUT.mkdir(exist_ok=True)
WEEKS = {"2025-01-06": "6-12 January", "2025-06-23": "23-29 June"}
OBS, MODEL, REFC = "#222222", "#0072B2", st.NEUTRAL
CURT = ["onwind", "offwind-ac", "offwind-dc", "offwind-float", "solar", "solar-hsat"]


def pred(d, w):
    df = pd.read_csv(d / f"weeks/{w}/predictions.csv", parse_dates=["time_local"])
    return df.dropna(subset=["price_observed"]).reset_index(drop=True)


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=300)
    plt.close(fig)
    print(OUT / f"{name}.png")


# 1. hourly price, negative observed hours shaded
fig, axes = plt.subplots(2, 1, figsize=(8.0, 5.6))
for ax, (w, label) in zip(axes, WEEKS.items()):
    r, nw = pred(REF, w), pred(NEW, w)
    t = nw.time_local
    neg = nw.price_observed < 0
    for ti in t[neg]:
        ax.axvspan(ti, ti + pd.Timedelta("1h"), color="#F0E442", alpha=0.45, lw=0)
    ax.step(t, r.price_model, where="post", color=REFC, lw=1.2)
    ax.step(t, nw.price_observed, where="post", color=OBS, lw=1.2)
    ax.step(t, nw.price_model, where="post", color=MODEL, lw=1.3)
    ax.axhline(0, color="#222222", lw=0.6)
    ax.set_title(f"Day-ahead price DE-LU, {label} 2025, EUR/MWh", loc="left")
st.legend_squares(axes[0], [(OBS, "observed"), (REFC, "reference (main, 5f)"), (MODEL, "model 7a (EEG bids)"),
                            ("#F0E442", "observed price < 0")], loc="upper right", ncol=2)
save(fig, "price_hourly")

# 2. price duration curves
fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.4))
for ax, (w, label) in zip(axes, WEEKS.items()):
    r, nw = pred(REF, w), pred(NEW, w)
    x = np.arange(len(nw))
    for s, c, lab in ((r.price_model, REFC, "6b"), (nw.price_observed, OBS, "observed"), (nw.price_model, MODEL, "7a")):
        ax.plot(x, np.sort(s.values)[::-1], color=c, lw=1.4, label=lab)
    ax.axhline(0, color="#222222", lw=0.6)
    ax.set_title(f"Price duration, {label}, EUR/MWh", loc="left")
    ax.set_xlabel("hours of the week, sorted")
st.legend_squares(axes[1], [(OBS, "observed"), (REFC, "reference"), (MODEL, "7a")], loc="upper right")
save(fig, "price_duration")

# 4. curtailment: hourly market-run and TSO (grid - market) curtailment; by carrier in GWh
def curt_by_carrier(path):
    n = pypsa.Network(path)
    g = n.generators.index[n.generators.carrier.isin(CURT) & n.generators.bus.str.startswith("DE")]
    avail = n.get_switchable_as_dense("Generator", "p_max_pu")[g] * n.generators.p_nom[g]
    c = (avail - n.generators_t.p[g]).clip(lower=0)
    return c.T.groupby(n.generators.carrier[g].map(GRP)).sum().T


fig, axes = plt.subplots(2, 2, figsize=(9.0, 5.6))
rows = []
for j, (w, label) in enumerate(WEEKS.items()):
    r, nw = pred(REF, w), pred(NEW, w)
    t = nw.time_local
    ax = axes[0, j]
    ax.step(t, r.curtailment_market_run / 1e3, where="post", color=REFC, lw=1.2)
    ax.step(t, nw.curtailment_market_run / 1e3, where="post", color=MODEL, lw=1.2)
    ax.set_title(f"Market-run curtailment, {label}, GW", loc="left")
    ax = axes[1, j]
    ax.step(t, nw.curtailment_observed / 1e3, where="post", color=OBS, lw=1.2)
    ax.step(t, r.curtailment_model / 1e3, where="post", color=REFC, lw=1.2)
    ax.step(t, nw.curtailment_model / 1e3, where="post", color=MODEL, lw=1.2)
    ax.set_title(f"TSO curtailment (grid - market), {label}, GW", loc="left")
st.legend_squares(axes[1, 1], [(OBS, "observed"), (REFC, "reference"), (MODEL, "7a")], loc="upper right")
save(fig, "curtailment_hourly")

