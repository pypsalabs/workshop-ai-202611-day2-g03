"""Figures of the line-limit check (agent "lines"). Read-only on solved weeks and resources.

usage: python workshop/notes/grid/plot_lines.py [results dir] [run name]
Writes workshop/notes/grid/lines_*.png
"""
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.colors import Normalize

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
sys.path.insert(0, str(ROOT / "workshop/notes/grid"))
import studystyle as st  # noqa: E402
from diag_market_flows import flows  # noqa: E402

res = sys.argv[1] if len(sys.argv) > 1 else "results/de-backcast-2025-nordic"
run = sys.argv[2] if len(sys.argv) > 2 else "de-backcast-2025-nordic"
OUT = ROOT / "workshop/notes/grid"
WEEKS = {"2025-01-06": "6-12 Jan", "2025-06-23": "23-29 Jun"}
st.use()

# substations of the elements BNetzA lists as most overloaded (Quartalsbericht Netzengpassmanagement Q4 2023, Tab. 6)
from diag_corridors import PAIRS, SUB  # noqa: E402

data = {w: flows(res, w) for w in WEEKS}
shapes = gpd.read_file(f"resources/{run}/country_shapes.geojson")

# ---- 1. map: share of hours at the limit, grid run vs market schedule --------------------------------------
fig, axes = plt.subplots(2, 2, figsize=(7.2, 8.4), layout="none")
fig.subplots_adjust(left=0.01, right=0.99, top=0.88, bottom=0.08, wspace=0.02, hspace=0.08)
norm = Normalize(0, 0.8)
cmap = plt.get_cmap("magma_r")
for i, (w, lab) in enumerate(WEEKS.items()):
    g, sl, lim, inner, F = data[w]
    share = {"grid": (F["grid_solved"][inner].abs() / lim[inner] >= 0.99).mean(),
             "market": (F["market"][inner].abs() / lim[inner] > 1.0).mean()}
    for j, key in enumerate(["grid", "market"]):
        ax = axes[i, j]
        shapes.plot(ax=ax, color=st.LAND, edgecolor="#222222", linewidth=0.5)
        L = g.lines.loc[inner]
        seg = [[(g.buses.x[a], g.buses.y[a]), (g.buses.x[b], g.buses.y[b])] for a, b in zip(L.bus0, L.bus1)]
        v = share[key].values
        col = [cmap(norm(x)) if x > 0 else "#bdbdbd" for x in v]
        lw = 0.6 + 2.2 * np.sqrt(lim[inner].values / lim[inner].max())
        order = np.argsort(v)
        ax.add_collection(LineCollection([seg[k] for k in order], colors=[col[k] for k in order],
                                         linewidths=lw[order], zorder=2))
        for nm in {p for pr in PAIRS for p in pr}:
            la, lo = SUB[nm]
            ax.plot(lo, la, "o", ms=3, mfc="white", mec="#222222", mew=0.7, zorder=3)
        ax.set_xlim(5.7, 15.2)
        ax.set_ylim(47.2, 55.2)
        ax.set_aspect(1 / np.cos(np.radians(51)))
        st.map_axes(ax)
        ttl = "grid run: hours at the limit" if key == "grid" else "market schedule on the grid: hours over the limit"
        ax.set_title(f"{lab}, {ttl}", loc="left", fontsize=8, fontweight="normal")
        n_mean = (F["grid_solved"][inner].abs() / lim[inner] >= 0.99).sum(axis=1).mean() if key == "grid" else \
            (F["market"][inner].abs() / lim[inner] > 1.0).sum(axis=1).mean()
        ax.text(0.02, 0.02, f"lines at/over limit per hour: {n_mean:.1f} of {len(inner)}", transform=ax.transAxes, zorder=5,
                bbox=dict(facecolor="white", edgecolor="none", pad=1.5),
                fontsize=7.5, color="#222222")
fig.suptitle("German lines at their limit (0.7 x rating), share of hours, training weeks 2025", x=0.01, ha="left",
             fontweight="bold", fontsize=10)
fig.text(0.01, 0.935, "Circles: substations of the 25 elements BNetzA lists as most overloaded (Q4 2023). "
         "Market schedule = DC power flow of the market run's dispatch.", fontsize=7, color="#666666")
cax = fig.add_axes([0.3, 0.04, 0.4, 0.012])
sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
st.colorbar(fig, sm, cax, "share of hours (grey: never)", ticks=[0, 0.2, 0.4, 0.6, 0.8])
fig.savefig(OUT / "lines_at_limit_map.png", dpi=300)
plt.close(fig)

# ---- 2. flow over north-south cuts vs capacity, hourly ----------------------------------------------------------
CUTS = [53.0, 51.5]
fig, axes = plt.subplots(len(CUTS), 2, figsize=(8.4, 5.4), sharey="row")
for i, cut_lat in enumerate(CUTS):
    for j, (w, lab) in enumerate(WEEKS.items()):
        g, sl, lim, inner, F = data[w]
        y0, y1 = g.lines.loc[inner, "bus0"].map(g.buses.y), g.lines.loc[inner, "bus1"].map(g.buses.y)
        cut = inner[((y0 - cut_lat) * (y1 - cut_lat) < 0).values]
        sign = np.where(g.lines.loc[cut, "bus0"].map(g.buses.y) > cut_lat, 1, -1)
        ax = axes[i, j]
        cap = lim[cut].sum() / 1e3
        fg = (F["grid_solved"][cut] * sign).sum(axis=1) / 1e3
        fm = (F["market"][cut] * sign).sum(axis=1) / 1e3
        t = fg.index
        ax.axhline(cap, color="#222222", lw=0.9, ls=(0, (4, 2)))
        ax.annotate(f"sum of limits {cap:.0f}", (t[0], cap), xytext=(2, -9), textcoords="offset points",
                    fontsize=7.5, color="#222222")
        ax.plot(t, fm, color=st.ORANGE, lw=1.1)
        ax.plot(t, fg, color=st.BLUE, lw=1.1)
        lo = min(lo, fg.min(), fm.min()) if j else min(0, fg.min(), fm.min())
        ax.set_ylim(lo - 1, cap * 1.12)
        ax.text(0.99, 0.02, f"max: market schedule {fm.max():.0f}, grid run {fg.max():.0f}", transform=ax.transAxes,
                ha="right", fontsize=7.5, color="#222222")
        if i == 1 and j == 1:
            st.legend_squares(ax, [(st.ORANGE, "market schedule (DC power flow of market dispatch)"),
                                   (st.BLUE, "grid run")], loc="upper right", bbox_to_anchor=(1, 0.9), fontsize=7)
        ax.set_title(f"{lab}: north-to-south over {cut_lat} N ({len(cut)} lines), GW", loc="left", fontsize=8.5)
        ax.xaxis.set_major_locator(plt.matplotlib.dates.DayLocator())
        ax.xaxis.set_major_formatter(plt.matplotlib.dates.DateFormatter("%d"))
fig.suptitle("Flow across German north-south cuts vs their capacity, hourly, 2025", x=0.01, ha="left",
             fontweight="bold", fontsize=10)
fig.savefig(OUT / "lines_ns_cut_flow.png", dpi=300)
plt.close(fig)

# ---- 3. capacities: transfer resolution check + the BNetzA elements in the model ------------------------------
tc = pd.read_csv(OUT / "transfer_capacity.csv")
fig, (a, b) = plt.subplots(1, 2, figsize=(9.6, 4.6), width_ratios=[1, 1.35])
x = np.arange(len(tc))
wdt = 0.26
for k, (col, c, lab) in enumerate([("clustered_gw", st.BLUE, "model, 100 German nodes"),
                                   ("simplified_gw", "#222222", "~470 German nodes, all 220/380 kV lines"),
                                   ("simplified_no220_gw", st.NEUTRAL, "~470 nodes, 220 kV limits ignored")]):
    st.bars(a, x + (k - 1) * wdt, tc[col].values, color=c, width=wdt, fmt="{:.0f}")
a.set_xticks(x, [f"N of {r.src_lat:g}\nto S of {r.snk_lat:g}" for r in tc.itertuples()], fontsize=7.5)
st.legend_squares(a, [(st.BLUE, "model, 100 German nodes"), ("#222222", "~470 nodes, all 220/380 kV lines"),
                      (st.NEUTRAL, "~470 nodes, 220 kV limits ignored")], fontsize=7)
a.set_ylim(0, tc[["clustered_gw", "simplified_gw", "simplified_no220_gw"]].max().max() * 1.45)
a.set_title("Max. north-south transfer with redispatch, GW", loc="left", fontsize=8.5)

rows = []
for (p, q) in PAIRS:
    r = {"element": f"{p}-{q}"}
    for w in WEEKS:
        g, sl, lim, inner, F = data[w]
        de = g.buses.index[(g.buses.country == "DE") & (g.buses.carrier == "AC")]
        xy = g.buses.loc[de]

        def node(nm):
            la, lo = SUB[nm]
            return ((xy.y - la) ** 2 + ((xy.x - lo) * np.cos(np.radians(la))) ** 2).idxmin()
        na, nb = node(p), node(q)
        L = inner[((g.lines.loc[inner, "bus0"] == na) & (g.lines.loc[inner, "bus1"] == nb)
                   | (g.lines.loc[inner, "bus0"] == nb) & (g.lines.loc[inner, "bus1"] == na)).values]
        if na == nb or len(L) == 0:
            r[f"m_{w}"] = r[f"g_{w}"] = np.nan
            r["note"] = "inside one node" if na == nb else "no direct line"
        else:
            r[f"m_{w}"] = (F["market"][L[0]].abs() / lim[L[0]] > 1).mean()
            r[f"g_{w}"] = (F["grid_solved"][L[0]].abs() / lim[L[0]] >= 0.99).mean()
            r["note"] = f"{lim[L[0]]:.0f} MW"
    rows.append(r)
df = pd.DataFrame(rows).iloc[::-1].reset_index(drop=True)
y = np.arange(len(df))
h = 0.2
for k, (col, c) in enumerate([("m_2025-01-06", st.ORANGE), ("m_2025-06-23", st.YELLOW),
                              ("g_2025-01-06", st.BLUE), ("g_2025-06-23", st.SKY)]):
    b.barh(y + (1.5 - k) * h, df[col].fillna(0), height=h, color=c, linewidth=0)
for yi, r in zip(y, df.itertuples()):
    b.annotate(r.note, (0, yi), xytext=(-2, 0), textcoords="offset points", ha="right", va="center", fontsize=6.5,
               color="#666666")
b.set_yticks(y, df.element, fontsize=7)
b.tick_params(axis="y", pad=62)
b.grid(axis="y", visible=False)
b.grid(axis="x", visible=True)
b.set_xlim(0, 1)
st.legend_squares(b, [(st.ORANGE, "market schedule over limit, Jan"), (st.YELLOW, "market schedule over limit, Jun"),
                      (st.BLUE, "grid run at limit, Jan"), (st.SKY, "grid run at limit, Jun")],
                  loc="lower right", fontsize=7)
b.set_title("BNetzA's most overloaded elements (Q4 2023) in the model,\nshare of hours (model limit in grey)",
            loc="left", fontsize=8.5)
fig.suptitle("German transmission capacity in the model, north-south, 2025", x=0.01, ha="left",
             fontweight="bold", fontsize=10)
fig.savefig(OUT / "lines_corridor_capacity.png", dpi=300)
plt.close(fig)
print("written", [p.name for p in OUT.glob("lines_*.png")])
