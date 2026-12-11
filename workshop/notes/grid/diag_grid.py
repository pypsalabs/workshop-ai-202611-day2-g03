"""WP4 diagnosis: where and why the grid run curtails (read-only on solved weeks).

usage: python workshop/notes/grid/diag_grid.py <results dir> <monday>
"""
import sys
import numpy as np
import pandas as pd
import pypsa

res, week = sys.argv[1], sys.argv[2]
d = f"{res}/backcast/weeks/{week}"
g = pypsa.Network(f"{d}/solved_grid.nc")
m = pypsa.Network(f"{d}/solved_market.nc")
CARR = ["onwind", "offwind-ac", "offwind-dc", "offwind-float", "solar", "solar-hsat", "ror"]

def curt(n):
    gens = n.generators.index[n.generators.carrier.isin(CARR) & (n.generators.bus.map(n.buses.country) == "DE")]
    avail = n.get_switchable_as_dense("Generator", "p_max_pu")[gens] * n.generators.p_nom[gens]
    return (avail - n.generators_t.p[gens]).clip(lower=0), gens

cg, gens = curt(g)
cm, _ = curt(m)
start = pd.Timestamp(week) - pd.Timedelta(hours=1)
sl = cg.index >= start
print(f"== {week}: German curtailment GWh (scored window), grid / market")
by = lambda c, n: c[sl].sum().groupby(n.generators.carrier).sum() / 1e3
print(pd.DataFrame({"grid": by(cg, g), "market": by(cm, m)}).round(1))
y = g.buses.y
lat = g.generators.loc[gens, "bus"].map(y)
reg = pd.cut(lat, [0, 50.5, 52.0, 60], labels=["south <50.5", "mid", "north >52"])
print("grid-run curtailment GWh by region x carrier")
print((cg[sl].sum().groupby([reg, g.generators.loc[gens, "carrier"]]).sum() / 1e3).unstack().round(1))

# German lines loading
de = g.buses.index[g.buses.country == "DE"]
lines = g.lines
inner = lines.index[lines.bus0.isin(de) & lines.bus1.isin(de)]
cross = lines.index[lines.bus0.isin(de) ^ lines.bus1.isin(de)]
lim = lines.s_nom * lines.s_max_pu
load = g.lines_t.p0.abs()[sl] / lim
print(f"\nDE buses {len(de)}, inner AC lines {len(inner)}, cross-border AC {len(cross)}, s_max_pu {lines.s_max_pu.unique()}")
print("inner lines: share of hours at >=99% loading, top 10")
sat = (load[inner] >= 0.99).mean().sort_values(ascending=False)
top = sat.head(10)
print(pd.DataFrame({"sat": top.round(2), "bus0": lines.loc[top.index, "bus0"], "bus1": lines.loc[top.index, "bus1"],
                    "lat0": lines.loc[top.index, "bus0"].map(y).round(1), "lat1": lines.loc[top.index, "bus1"].map(y).round(1),
                    "limit_MW": lim[top.index].round(0)}))
print(f"mean over inner lines of saturated-hour share: {sat.mean():.3f}; lines ever saturated: {(sat>0).sum()}")

# north-south cut: inner lines crossing latitude 51.5
cut = [l for l in inner if (y[lines.bus0[l]] - 51.5) * (y[lines.bus1[l]] - 51.5) < 0]
f = g.lines_t.p0[cut][sl].copy()
sign = np.where(g.buses.y[lines.loc[cut, "bus0"]].values > 51.5, 1, -1)  # + = north->south
ns = (f * sign).sum(axis=1)
print(f"\nN->S flow over 51.5N cut: {len(cut)} lines, limit {lim[cut].sum()/1e3:.1f} GW, "
      f"flow mean {ns.mean()/1e3:.1f} GW, max {ns.max()/1e3:.1f} GW, hours >=90% {((ns/lim[cut].sum())>=0.9).mean():.2f}")

# links (DC) touching DE
lk = g.links.index[(g.links.bus0.isin(de) | g.links.bus1.isin(de)) & (g.links.carrier == "DC")]
print(f"DC links touching DE: {len(lk)}", list(zip(g.links.loc[lk, 'bus0'], g.links.loc[lk, 'bus1'], g.links.loc[lk, 'p_nom'].round(0))))

# net export DE grid vs market
def net_export(n):
    debus = n.buses.index[n.buses.country.isin(["DE", "LU"])]
    tot = 0
    for c in ["Line", "Link"]:
        df = n.static(c); p0 = n.dynamic(c).p0
        if c == "Link":
            df = df[df.carrier.isin(["DC", ""]) | df.carrier.str.contains("DC")]
        out = df.index[df.bus0.isin(debus) & ~df.bus1.isin(debus)]
        inn = df.index[~df.bus0.isin(debus) & df.bus1.isin(debus)]
        tot = tot + p0[out].sum(axis=1) - p0[inn].sum(axis=1)
    return tot
eg, em = net_export(g)[sl], net_export(m)[sl]
print(f"\nnet export DE-LU GW mean: grid {eg.mean()/1e3:.1f}, market {em.mean()/1e3:.1f}; "
      f"mean |grid-market| {(eg-em).abs().mean()/1e3:.1f} GW")
# dispatch by carrier DE grid vs market
def disp(n):
    gg = n.generators.index[n.generators.bus.map(n.buses.country) == "DE"]
    return n.generators_t.p[gg][sl].sum().groupby(n.generators.carrier).sum() / 1e3
print("German generation GWh grid vs market (diff = redispatch)")
dd = pd.DataFrame({"grid": disp(g), "market": disp(m)}); dd["diff"] = dd.grid - dd.market
print(dd[dd.abs().max(axis=1) > 1].round(0))
# storage
for c in ["StorageUnit", "Store"]:
    df = g.static(c)
print("total German load-shedding grid MWh:", g.generators_t.p[g.generators.index[g.generators.carrier=='load shedding']].sum().sum().round(0))
