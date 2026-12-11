"""Max north->south transfer with redispatch, clustered vs simplified network (DC power flow, LP).

Sources: German clusters north of lat_src, each at most its wind capacity; sinks: clusters south of
lat_snk, each at most its mean load. Maximise the transfer subject to every German line (and the
lines to neighbours) at most 0.7 x s_nom. In the simplified network each cluster's injection is
spread evenly over its member buses, so the only difference is the resolution of the grid.
Variant "no220": 220 kV line limits ignored in the simplified network (their impedance is scaled to
the 380 kV type by capacity, so they attract more flow than in reality).
Network-only: no observed data, no weather.

usage: python workshop/notes/grid/diag_resolution_lp.py [run name]
"""
import sys
import numpy as np
import pandas as pd
import pypsa
from scipy.optimize import linprog

run = sys.argv[1] if len(sys.argv) > 1 else "de-backcast-2025-nordic"
R = f"resources/{run}"
s = pypsa.Network(f"{R}/networks/simplified.nc")
c = pypsa.Network(f"{R}/networks/composed_2025.nc")
bm = pd.read_csv(f"{R}/busmap_cluster_network.csv", index_col=0).iloc[:, 0]
SMAX = 0.7
cb = c.buses[c.buses.carrier == "AC"]
de = cb.index[cb.country == "DE"]
wind = c.generators[c.generators.carrier.str.contains("wind")].groupby("bus").p_nom.sum().reindex(de).fillna(0)
load = c.loads_t.p_set.mean().groupby(c.loads.bus).sum().reindex(de).fillna(0)


def ptdf(n):
    n.determine_network_topology()
    n.calculate_dependent_values()
    sub = max(n.sub_networks.obj, key=lambda sn: (sn.buses().country == "DE").sum())
    sub.calculate_PTDF()
    br = sub.branches_i()
    P = pd.DataFrame(sub.PTDF, index=br, columns=sub.buses_i()).loc["Line"]
    return P


def maxflow(n, P, M, clusters, ub, skip=None):
    """M: buses x clusters distribution matrix."""
    L = n.lines.loc[P.index]
    keep = L.bus0.map(n.buses.country).eq("DE") | L.bus1.map(n.buses.country).eq("DE")
    if skip is not None:
        keep &= ~skip.reindex(P.index).fillna(False)
    A = P.loc[keep].values @ M  # line flow per MW injected at cluster
    lim = SMAX * L.s_nom[keep].values
    k = len(clusters)
    src = np.array([ub[c_] > 0 for c_ in clusters])  # sign of each cluster: + source, - sink
    # variables x_k >= 0: |injection|; injection = sgn * x
    sgn = np.where(src, 1.0, -1.0)
    Aeq = np.array([sgn])  # balance
    Aub = np.vstack([A * sgn, -A * sgn])
    bub = np.concatenate([lim, lim])
    cobj = -np.where(src, 1.0, 0.0)  # maximise sum of sources
    res = linprog(cobj, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=[0], bounds=[(0, abs(ub[c_])) for c_ in clusters],
                  method="highs")
    flows = A @ (sgn * res.x)
    binding = pd.Series(np.abs(flows) / lim, P.index[keep])
    return -res.fun, binding


Pc = ptdf(c)
Ps = ptdf(s)
rows = []
for (a, b) in [(53.0, 51.5), (52.0, 50.5), (53.5, 52.5), (52.5, 49.5)]:
    north = wind[cb.y[de] > a]
    south = load[cb.y[de] < b]
    ub = pd.concat([north, -south])
    clusters = list(ub.index)
    Mc = pd.DataFrame(0.0, Pc.columns, clusters)
    for c_ in clusters:
        Mc.loc[c_, c_] = 1.0
    Ms = pd.DataFrame(0.0, Ps.columns, clusters)
    for c_ in clusters:
        mem = bm.index[bm == c_].intersection(Ps.columns)
        Ms.loc[mem, c_] = 1.0 / len(mem)
    tc, bc = maxflow(c, Pc, Mc.values, clusters, ub)
    ts, bs = maxflow(s, Ps, Ms.values, clusters, ub)
    is220 = s.lines.index.to_series().str.contains("-220")
    ts2, bs2 = maxflow(s, Ps, Ms.values, clusters, ub, skip=is220)
    print(f"north of {a} (wind {north.sum()/1e3:.1f} GW) -> south of {b} (load {south.sum()/1e3:.1f} GW): "
          f"max transfer clustered {tc/1e3:.1f} GW, simplified {ts/1e3:.1f} GW ({ts/tc:.2f}), "
          f"simplified w/o 220 kV limits {ts2/1e3:.1f} GW ({ts2/tc:.2f}); "
          f"binding lines c/s/s380: {(bc>0.999).sum()}/{(bs>0.999).sum()}/{(bs2>0.999).sum()}")
    rows.append(dict(src_lat=a, snk_lat=b, clustered_gw=tc / 1e3, simplified_gw=ts / 1e3, simplified_no220_gw=ts2 / 1e3))
pd.DataFrame(rows).round(2).to_csv("workshop/notes/grid/transfer_capacity.csv", index=False)
