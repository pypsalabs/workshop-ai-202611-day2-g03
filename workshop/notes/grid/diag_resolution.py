"""Is the 100-node German grid more permeable than the ~470-node grid it was clustered from?

For a north->south transfer pattern (sources: German nodes north of a latitude, weighted by their
wind capacity; sinks: German nodes south of another latitude, weighted by their mean load), compute
the transfer at which the first line reaches 0.7 x s_nom (DC power flow, PTDF), in
  - the clustered network (what the model solves), and
  - the simplified network (all 220/380 kV lines of OSM, mapped to 380 kV, before clustering),
with the same cluster-level pattern (each cluster's share spread evenly over its simplified buses).
Also reports how many lines are at the limit at 1.0x / 1.5x / 2x that transfer, and the flow on the
51.5 N cut. Network-only diagnostic: no observed data, no weather of any week.

usage: python workshop/notes/grid/diag_resolution.py [run name]
"""
import sys
import numpy as np
import pandas as pd
import pypsa

run = sys.argv[1] if len(sys.argv) > 1 else "de-backcast-2025-nordic"
R = f"resources/{run}"
s = pypsa.Network(f"{R}/networks/simplified.nc")
c = pypsa.Network(f"{R}/networks/composed_2025.nc")
bm = pd.read_csv(f"{R}/busmap_cluster_network.csv", index_col=0).iloc[:, 0]
SMAX = 0.7

# cluster-level pattern
cb = c.buses[c.buses.carrier == "AC"]
de = cb.index[cb.country == "DE"]
wind = c.generators[c.generators.carrier.str.contains("wind")].groupby("bus").p_nom.sum().reindex(de).fillna(0)
load = c.loads_t.p_set.mean().groupby(c.loads.bus).sum().reindex(de).fillna(0)


def pattern(lat_src, lat_snk):
    src = wind[cb.y[de] > lat_src]
    snk = load[cb.y[de] < lat_snk]
    return pd.concat([src / src.sum(), -snk / snk.sum()])


def ptdf_net(n):
    n.determine_network_topology()
    n.calculate_dependent_values()
    sub = max(n.sub_networks.obj, key=lambda sn: (sn.buses().country == "DE").sum())
    sub.calculate_PTDF()
    return sub, pd.DataFrame(sub.PTDF, index=sub.branches_i(), columns=sub.buses_i())


def analyse(n, inj, name, cut_lat=51.5):
    sub, P = ptdf_net(n)
    inj = inj.reindex(P.columns).fillna(0)
    f = P.values @ inj.values  # MW per MW of transfer
    br = sub.branches_i()
    lines = br[br.get_level_values(0) == "Line"].get_level_values(1)
    f = pd.Series(f, br).loc["Line"]
    L = n.lines.loc[lines]
    lim = SMAX * L.s_nom
    y = n.buses.y
    detouch = L.bus0.map(n.buses.country).eq("DE") | L.bus1.map(n.buses.country).eq("DE")
    tmax = (lim / f.abs().replace(0, np.nan))[detouch].sort_values()
    t1 = tmax.iloc[0]
    y0, y1 = L.bus0.map(y), L.bus1.map(y)
    cut = ((y0 - cut_lat) * (y1 - cut_lat) < 0) & detouch & L.bus0.map(n.buses.country).eq(L.bus1.map(n.buses.country))
    sign = np.where(y0[cut] > cut_lat, 1, -1)
    cutflow = (f[cut] * sign).sum()  # = 1 if all transfer crosses the cut
    cutlim = lim[cut].sum()
    print(f"  {name}: DE lines {detouch.sum()}, first line at limit at transfer {t1/1e3:.1f} GW; "
          f"lines at limit by 1.5x / 2x / 3x that: {(tmax <= 1.5*t1).sum()} / {(tmax <= 2*t1).sum()} / {(tmax <= 3*t1).sum()}; "
          f"cut {cut_lat}N: {cut.sum()} lines, limit {cutlim/1e3:.1f} GW, share of transfer {cutflow:.2f}; "
          f"transfer at which 5th / 10th line binds {tmax.iloc[4]/1e3:.1f} / {tmax.iloc[9]/1e3:.1f} GW")
    top = tmax.head(8)
    return pd.DataFrame({"t_GW": (top / 1e3).round(2), "lim_MW": lim[top.index].round(0),
                         "lat0": y0[top.index].round(2), "lon0": L.bus0.map(n.buses.x)[top.index].round(2),
                         "lat1": y1[top.index].round(2), "lon1": L.bus1.map(n.buses.x)[top.index].round(2)}), tmax


for (a, b) in [(53.0, 51.5), (52.0, 50.5), (53.5, 52.5)]:
    pat = pattern(a, b)
    print(f"\n== sources north of {a} N (wind-weighted), sinks south of {b} N (load-weighted)")
    top_c, tc = analyse(c, pat, "clustered ")
    # spread cluster shares evenly over member simplified buses
    members = bm[bm.isin(pat.index)]
    cnt = members.value_counts()
    inj_s = pd.Series(pat[members].values / cnt[members].values, members.index)
    top_s, ts = analyse(s, inj_s, "simplified")
    print("  ratio simplified/clustered, first line:", round(ts.iloc[0] / tc.iloc[0], 2),
          "| 10th line:", round(ts.iloc[9] / tc.iloc[9], 2))
    print("  first binding lines, simplified:\n" + top_s.to_string())
    print("  first binding lines, clustered:\n" + top_c.to_string())
