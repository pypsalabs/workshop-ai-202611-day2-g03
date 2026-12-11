"""WP3 diagnostics: marginal costs by carrier in DE, price-setting carrier, net exports."""
import sys
import pandas as pd, pypsa
pd.set_option("display.width", 200)
week = sys.argv[1]
n = pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{week}/solved_market.nc")
g = n.generators
mc = n.get_switchable_as_dense("Generator", "marginal_cost")
de = g.index[g.bus.map(n.buses.country) == "DE"]
print("DE buses:", n.buses.index[n.buses.country == "DE"].tolist()[:5])
tab = pd.DataFrame({"p_nom": g.loc[de].groupby("carrier").p_nom.sum() / 1e3,
                    "mc_mean": mc[de].mean().groupby(g.loc[de].carrier).mean(),
                    "mc_min": mc[de].mean().groupby(g.loc[de].carrier).min(),
                    "mc_max": mc[de].mean().groupby(g.loc[de].carrier).max(),
                    "eff_min": g.loc[de].groupby("carrier").efficiency.min(),
                    "eff_max": g.loc[de].groupby("carrier").efficiency.max(),
                    "gen_GW": n.generators_t.p[de].mean().groupby(g.loc[de].carrier).sum() / 1e3,
                    "pmaxpu": n.get_switchable_as_dense("Generator", "p_max_pu")[de].mean().groupby(g.loc[de].carrier).mean()})
print(tab.round(2))
# price
debus = n.buses.index[(n.buses.country == "DE") & (n.buses.carrier == "AC")]
price = n.buses_t.marginal_price[debus[0]]
print("price describe", price.describe().round(1).to_dict())
# marginal units: DE gens with 0<p<p_max (partially loaded)
pmax = n.get_switchable_as_dense("Generator", "p_max_pu")[de] * g.loc[de, "p_nom"]
p = n.generators_t.p[de]
part = (p > 1) & (p < pmax - 1)
setter = pd.Series({t: ",".join(sorted(set(g.loc[part.columns[part.loc[t]], "carrier"]))) for t in n.snapshots})
print(setter.value_counts().head(15))
# exports by neighbour: sum of link/line flows across DE border
for c, df, b0, b1 in [("Link", n.links_t.p0, n.links.bus0, n.links.bus1), ("Line", n.lines_t.p0, n.lines.bus0, n.lines.bus1)]:
    tbl = n.static(c) if hasattr(n, "static") else getattr(n, c.lower() + "s")
    c0 = b0.map(n.buses.country); c1 = b1.map(n.buses.country)
    out = df.loc[:, (c0 == "DE") & (c1 != "DE")].T.groupby(c1).sum().T
    inn = -df.loc[:, (c1 == "DE") & (c0 != "DE")].T.groupby(c0).sum().T
    flows = out.add(inn, fill_value=0)
    if not flows.empty:
        print(c, "net export DE->X, GW mean:", (flows.mean() / 1e3).round(2).to_dict())
        print(c, "total net export GW: mean", round(flows.sum(1).mean()/1e3,1), "max", round(flows.sum(1).max()/1e3,1), "min", round(flows.sum(1).min()/1e3,1))
# neighbour prices
nb = n.buses[n.buses.carrier == "AC"].groupby("country").apply(lambda d: d.index[0])
print((n.buses_t.marginal_price[nb.values].mean().rename(dict(zip(nb.values, nb.index)))).round(1).to_dict())
