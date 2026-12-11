"""Would the market schedule overload the German grid? DC power flow (PTDF, lossless) of the market
run's dispatch on the grid run's network (all line limits), German inner lines. Read-only on a
solved week. The grid run itself has line losses, so the PTDF reproduces its own flows only to
about 50 MW on average (max about 500 MW).

usage: python workshop/notes/grid/diag_market_flows.py <results dir> <monday>
"""
import sys
import numpy as np
import pandas as pd
import pypsa


def injection(n):
    inj = (n.generators_t.p * n.generators.sign).T.groupby(n.generators.bus).sum().T
    inj = inj.add(n.storage_units_t.p.T.groupby(n.storage_units.bus).sum().T, fill_value=0)
    inj = inj.sub(n.loads_t.p.T.groupby(n.loads.bus).sum().T, fill_value=0)
    dc = n.links.index[n.links.carrier == "DC"]
    inj = inj.sub(n.links_t.p0[dc].T.groupby(n.links.bus0[dc]).sum().T, fill_value=0)
    inj = inj.sub(n.links_t.p1[dc].T.groupby(n.links.bus1[dc]).sum().T, fill_value=0)
    return inj.reindex(columns=n.buses.index, fill_value=0)


def flows(res, week):
    """Returns grid network, scored-window mask, limits, inner lines, and DC-PF flows of grid and market dispatch."""
    d = f"{res}/backcast/weeks/{week}"
    g = pypsa.Network(f"{d}/solved_grid.nc")
    m = pypsa.Network(f"{d}/solved_market.nc")
    sl = g.snapshots >= pd.Timestamp(week) - pd.Timedelta(hours=1)
    g.determine_network_topology()
    g.calculate_dependent_values()
    de = g.buses.index[(g.buses.country == "DE") & (g.buses.carrier == "AC")]
    sub = max(g.sub_networks.obj, key=lambda sn: sn.buses_i().isin(de).sum())
    sub.calculate_PTDF()
    P = pd.DataFrame(sub.PTDF, index=sub.branches_i(), columns=sub.buses_i()).loc["Line"]
    lim = (g.lines.s_nom * g.lines.s_max_pu)[P.index]
    inner = P.index[g.lines.loc[P.index, "bus0"].isin(de) & g.lines.loc[P.index, "bus1"].isin(de)]
    out = {}
    for name, n in [("grid", g), ("market", m)]:
        inj = injection(n)[P.columns].loc[sl]
        out[name] = pd.DataFrame(inj.values @ P.values.T, index=inj.index, columns=P.index)
    out["grid_solved"] = g.lines_t.p0.loc[sl, P.index]
    return g, sl, lim, inner, out


if __name__ == "__main__":
    res, week = sys.argv[1], sys.argv[2]
    g, sl, lim, inner, F = flows(res, week)
    err = (F["grid"][inner] - F["grid_solved"][inner]).abs()
    print(f"check: |PF - solved flow| on inner lines mean {err.mean().mean():.0f}, max {err.max().max():.0f} MW")
    y = g.buses.y
    for name in ["grid_solved", "market"]:
        f = F[name]
        ld = f[inner].abs() / lim[inner]
        over = ld > 0.99 if name == "grid_solved" else ld > 1.0
        excess = (f[inner].abs() - lim[inner]).clip(lower=0)
        print(f"== {week} {name}: inner lines {len(inner)}, mean # lines at/over limit per hour {over.sum(axis=1).mean():.1f}, "
              f"hours with any {over.any(axis=1).mean():.2f}, max loading {ld.max().max():.2f}, "
              f"mean summed overload {excess.sum(axis=1).mean()/1e3:.2f} GW")
        top = over.mean().sort_values(ascending=False).head(10)
        L = g.lines.loc[top.index]
        print(pd.DataFrame({"share_h": top.round(2), "max_load": ld[top.index].max().round(2),
                            "bus0": L.bus0, "bus1": L.bus1, "lat0": L.bus0.map(y).round(2), "lat1": L.bus1.map(y).round(2),
                            "lon0": L.bus0.map(g.buses.x).round(2), "limit": lim[top.index].round(0)}).to_string())
