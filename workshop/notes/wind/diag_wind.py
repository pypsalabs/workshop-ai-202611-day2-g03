"""Step 1 of WP1: how far is the model's German wind availability from measured output?

Uses the full-year network (2025 weather, fleet as in the baseline) and the measured
hourly output of 2025 without September (build_measured.py). Model hours of September
are dropped as well, so both sides cover the same hours.

Writes into workshop/notes/wind/:
  model_cf_2025.csv        hourly German capacity factor of the model (onwind, offwind as built,
                           offwind after moving capacity to the real farm clusters)
  diag_offshore_nodes.png  offshore capacity per node: model vs real farm clusters
  diag_cf.png              duration curves and hour-by-hour model vs measured capacity factor
Run: pixi run python workshop/notes/wind/diag_wind.py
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

HERE = ROOT / "workshop/notes/wind"
st.use()

# --- model ---------------------------------------------------------------------------------------
n = pypsa.Network(ROOT / "resources/de-backcast-2025/networks/backcast_2025.nc")
g = n.generators[n.generators.bus.map(n.buses.country) == "DE"]
on = g.index[g.carrier == "onwind"]
off = g.index[g.carrier.str.startswith("offwind") & (g.p_nom > 0)]
pmax = n.generators_t.p_max_pu


def cf(idx, p_nom):
    return (pmax[idx] * p_nom[idx]).sum(axis=1) / p_nom[idx].sum()


# offshore capacity per node as built, and moved to the real farm clusters
clusters = pd.read_csv(HERE / "offshore_clusters_de.csv", comment="#")
share = clusters.groupby("node").mw.sum() / clusters.mw.sum()
built = g.loc[off].groupby("bus").p_nom.sum()
target = (share * built.sum()).reindex(built.index.union(share.index), fill_value=0)
moved = g.loc[off, "p_nom"] * (target.reindex(g.loc[off, "bus"]).values / built.reindex(g.loc[off, "bus"]).values)

model = pd.DataFrame({
    "onwind": cf(on, g.p_nom),
    "offwind_built": cf(off, g.p_nom),
    "offwind_moved": cf(off, moved.fillna(0)),
})
model.index = pd.DatetimeIndex(model.index).rename("time_utc")
model.round(4).to_csv(HERE / "model_cf_2025.csv")

# --- measured ------------------------------------------------------------------------------------
meas = pd.read_csv(HERE / "measured_de_2025.csv", parse_dates=["time_utc"], index_col="time_utc")
inst = pd.read_csv(HERE / "installed_de_2025.csv", index_col="month", dtype={"month": str})
inst.index = pd.to_datetime(inst.index, format="%m.%Y") + pd.offsets.MonthEnd(0) + pd.Timedelta(hours=23)
inst = inst.reindex(inst.index.union(meas.index)).interpolate("time").reindex(meas.index)  # GW, end-of-month stocks
mcf = pd.DataFrame({"onwind": meas.onwind / inst.onwind / 1e3, "offwind": meas.offwind / inst.offwind / 1e3})

hours = mcf.index.intersection(model.index)
hours = hours[hours.month != 9]
mcf, model = mcf.loc[hours], model.loc[hours]
print("mean capacity factor, 2025 without September")
print(pd.concat([model.mean(), mcf.mean()], keys=["model", "measured"]).round(3))

# --- figure 1: offshore capacity per node ---------------------------------------------------------
regions = pd.Series({b: ("North Sea" if b in ("DE0 36AC", "DE0 44AC", "DE0 18AC") else "Baltic") for b in target.index})
order = target.index[np.lexsort((-built.reindex(target.index, fill_value=0).values, regions.values == "Baltic"))]
fig, ax = plt.subplots(figsize=(7.4, 3.4))
x = np.arange(len(order))
w = 0.38
ax.bar(x - w / 2, built.reindex(order, fill_value=0) / 1e3, w, color=st.NEUTRAL, linewidth=0)
ax.bar(x + w / 2, target.reindex(order) / 1e3, w, color=st.GROUPS["Offshore wind"], linewidth=0)
for i, b in enumerate(order):
    for dx, v in ((-w / 2, built.get(b, 0)), (w / 2, target[b])):
        if v > 50:
            ax.text(i + dx, v / 1e3 + 0.05, f"{v / 1e3:.1f}", ha="center", va="bottom", fontsize=7, color=st.TEXT)
ax.set_xticks(x, [f"{b.split()[1][:-2]}\n{regions[b]}" for b in order], fontsize=7.5)
nb = built[regions.reindex(built.index) == "Baltic"].sum() / built.sum()
ax.set_title(f"Offshore wind in Germany by model node, GW (Baltic share: model {nb:.0%}, "
             f"real {share[regions.reindex(share.index) == 'Baltic'].sum():.0%})", loc="left")
st.legend_squares(ax, [(st.NEUTRAL, "model as built"), (st.GROUPS["Offshore wind"], "real farm clusters")],
                  loc="upper right")
fig.savefig(HERE / "diag_offshore_nodes.png", dpi=200)

# --- figure 2: capacity factors -------------------------------------------------------------------
fig, axes = plt.subplots(2, 2, figsize=(10, 7))
series = {
    "Onshore wind": [("measured", mcf.onwind, st.TEXT), ("model", model.onwind, st.BLUE)],
    "Offshore wind": [("measured", mcf.offwind, st.TEXT), ("model as built", model.offwind_built, st.NEUTRAL),
                      ("model, capacity moved to real clusters", model.offwind_moved, st.BLUE)],
}
for j, (name, ss) in enumerate(series.items()):
    ax = axes[0, j]
    for lab, s, c in ss:
        v = np.sort(s.values)[::-1]
        ax.plot(np.arange(len(v)) / len(v) * 100, v, color=c, lw=1.4)
    ax.set_title(f"{name}, Germany 2025: capacity factor, sorted hours", loc="left")
    ax.set_xlabel("share of hours, % (September left out)")
    ax.set_ylim(0, 1)
    st.legend_squares(ax, [(c, f"{lab} (mean {s.mean():.2f})") for lab, s, c in ss], loc="upper right")

    ax = axes[1, j]
    meas_s = ss[0][1]
    bins = np.linspace(0, 1, 21)
    for lab, s, c in ss[1:]:
        b = pd.cut(s, bins)
        q = meas_s.groupby(b, observed=True).quantile([0.1, 0.5, 0.9]).unstack()
        mid = np.array([iv.mid for iv in q.index])
        cnt = s.groupby(b, observed=True).size().reindex(q.index)
        ok = cnt.values >= 20
        ax.fill_between(mid[ok], q[0.1][ok], q[0.9][ok], color=c, alpha=0.18, linewidth=0)
        ax.plot(mid[ok], q[0.5][ok], color=c, lw=1.6, marker="o", ms=3)
    ax.plot([0, 1], [0, 1], color=st.FAINT, lw=0.8, ls="--")
    ax.set_xlim(0, 1), ax.set_ylim(0, 1)
    ax.set_xlabel("model capacity factor in the hour")
    ax.set_title(f"{name}: measured capacity factor at a given model value", loc="left")
    ax.text(0.02, 0.97, "line: median of measured, band: 10 to 90 %; dashed: model = measured",
            transform=ax.transAxes, va="top", fontsize=7.5, color=st.TEXT)
fig.savefig(HERE / "diag_cf.png", dpi=200)
print("written", HERE / "diag_offshore_nodes.png", HERE / "diag_cf.png")
