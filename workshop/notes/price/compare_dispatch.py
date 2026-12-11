"""Model (market run) vs actual German generation by carrier over the scored week, GW mean / min / max."""
import sys
import pandas as pd, pypsa
week = sys.argv[1]
a = pd.read_csv(f"workshop/notes/price/actual_{week}.csv", index_col=0, parse_dates=True)
n = pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{week}/solved_market.nc")
t0 = pd.Timestamp(week); sl = slice(t0, t0 + pd.Timedelta("167h"))
g = n.generators; de = g.index[g.bus.map(n.buses.country) == "DE"]
m = n.generators_t.p[de].T.groupby(g.loc[de].carrier).sum().T.loc[sl] / 1e3
su = n.storage_units; sde = su.index[su.bus.map(n.buses.country) == "DE"]
m["PHS/hydro"] = n.storage_units_t.p[sde].sum(1).loc[sl] / 1e3
ld = n.loads_t.p[n.loads.index[n.loads.bus.map(n.buses.country) == "DE"]].sum(1).loc[sl] / 1e3
m["net import"] = ld - m.sum(1)
a = a.loc[sl] / 1e3
amap = {"lignite": "Fossil brown coal / lignite", "coal": "Fossil hard coal", "CCGT+OCGT": "Fossil gas", "oil": "Fossil oil",
        "biomass": "Biomass", "waste": "Waste", "onwind": "Wind onshore", "offwind-ac": "Wind offshore", "solar": "Solar",
        "ror": "Hydro Run-of-River"}
m["CCGT+OCGT"] = m.CCGT + m.OCGT
act = pd.DataFrame({k: a[v] for k, v in amap.items()})
act["PHS/hydro"] = a["Hydro pumped storage"] - a["Hydro pumped storage consumption"].abs() + a["Hydro water reservoir"]
act["net import"] = a["Cross border electricity trading"]  # Energy-Charts sign: positive = import (checked on 6 Jan 2025 and 12 Dec 2024)
act["load"] = a["Load"]; m["load"] = ld
rows = list(amap) + ["PHS/hydro", "net import", "load"]
out = pd.DataFrame({"model_mean": m[rows].mean(), "actual_mean": act[rows].mean(), "model_min": m[rows].min(), "actual_min": act[rows].min(),
                    "model_max": m[rows].max(), "actual_max": act[rows].max()}).round(1)
print(week); print(out)
print("actual check: sum gen - load + trading:", round((a[[v for v in amap.values()]].sum(1) + a["Hydro pumped storage"] + a["Hydro water reservoir"] + a["Others"] + a["Fossil coal-derived gas"] + a["Geothermal"] - a["Hydro pumped storage consumption"].abs() - a["Load"]).mean(), 1), "trading mean", round(a["Cross border electricity trading"].mean(), 1))
