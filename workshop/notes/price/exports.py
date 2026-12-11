"""German cross-border exchange in the model vs measured (training weeks only).

Usage: pixi run python workshop/notes/price/exports.py <monday> [market|grid]
Measured: workshop/notes/price/actual_<monday>.csv (Energy-Charts, 'Cross border electricity trading',
positive = import). Model: sum of line and link flows across the DE border, positive = export.
"""
import sys
import pandas as pd, pypsa

pd.set_option("display.width", 200)
week = sys.argv[1]
variant = sys.argv[2] if len(sys.argv) > 2 else "market"
n = pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{week}/solved_{variant}.nc")
t0 = pd.Timestamp(week)
sl = slice(t0, t0 + pd.Timedelta("167h"))
cty = n.buses.country

rows = []
for c in ("Line", "Link"):
    st = n.static(c)
    if st.empty:
        continue
    p0 = n.dynamic(c)["p0"]
    c0, c1 = st.bus0.map(cty), st.bus1.map(cty)
    for name in st.index[(c0 == "DE") != (c1 == "DE")]:
        sign = 1 if c0[name] == "DE" else -1
        other = c1[name] if sign == 1 else c0[name]
        cap = st.at[name, "s_nom" if c == "Line" else "p_nom"]
        smax = st.at[name, "s_max_pu"] if c == "Line" else st.at[name, "p_max_pu"]
        rows.append(dict(name=name, comp=c, carrier=st.at[name, "carrier"], other=other, sign=sign,
                         cap_mw=cap * smax, flow=sign * p0[name].loc[sl] if name in p0 else None))
br = pd.DataFrame(rows)
flows = pd.DataFrame({r["name"]: r["flow"] for _, r in br.iterrows() if r["flow"] is not None})
by_c = flows.T.groupby(br.set_index("name").loc[flows.columns, "other"]).sum().T / 1e3

print(f"== {week} {variant}: border branches")
cap = br.groupby(["other", "comp"]).cap_mw.sum().unstack().fillna(0) / 1e3
print("usable capacity, GW:\n", cap.round(2))
print("\nnet export DE->X, GW: mean / min / max")
print(pd.DataFrame({"mean": by_c.mean(), "min": by_c.min(), "max": by_c.max()}).round(2))
tot = by_c.sum(1)
a = pd.read_csv(f"workshop/notes/price/actual_{week}.csv", index_col=0, parse_dates=True).loc[sl]
act = -a["Cross border electricity trading"] / 1e3  # positive = export
print(f"\ntotal net export GW  model mean {tot.mean():.1f} (min {tot.min():.1f}, max {tot.max():.1f})"
      f" | measured mean {act.mean():.1f} (min {act.min():.1f}, max {act.max():.1f})")
print(f"hours exporting: model {(tot > 0).mean():.0%}, measured {(act > 0).mean():.0%};"
      f" correlation {tot.corr(act.reindex(tot.index)):.2f}")
# utilisation: share of hours where border branch is at its limit
util = flows.abs().div(br.set_index("name").loc[flows.columns, "cap_mw"]).clip(upper=1.0)
sat = (util > 0.99).mean().groupby(br.set_index("name").loc[flows.columns, "other"]).mean()
print("\nshare of hours at limit, per neighbour:", sat.round(2).to_dict())
# prices
nb = n.buses[n.buses.carrier == "AC"].groupby("country").apply(lambda d: d.index[0])
pr = n.buses_t.marginal_price[nb.values].loc[sl].rename(columns=dict(zip(nb.values, nb.index)))
print("\nmean price per country:", pr.mean().round(1).to_dict())
# DE net position by hour of day
print("\nby hour of day (model export, measured export, DE price):")
hd = pd.DataFrame({"model": tot, "measured": act.reindex(tot.index), "price_DE": pr["DE"]})
print(hd.groupby(hd.index.hour).mean().round(1).T.to_string())
