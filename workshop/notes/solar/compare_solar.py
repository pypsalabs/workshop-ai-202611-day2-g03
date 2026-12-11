"""Step 6h: model solar availability vs measured German solar, 2025 by month (no September).

Model: p_max_pu x p_nom of German solar carriers in the full-year network the weeks are cut from
(resources/<run>/networks/backcast_2025.nc), before calibrate() (which does not change solar availability).
Measured: Energy-Charts public net generation (fetch_solar_2025.py). Only hours with a positive day-ahead price
are compared, because at negative prices direct-marketed plants curtail for economic reasons. The two training
weeks are excluded from the ratios (no fitting on the scored weeks).
Writes series_model_solar_de_2025.csv (hourly model availability, MW) and prints monthly ratios.
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
RUN = "de-backcast-2025-nordic"
cache = HERE / "series_model_solar_de_2025.csv"
if not cache.exists():
    import pypsa

    n = pypsa.Network(f"resources/{RUN}/networks/backcast_2025.nc")
    g = n.generators
    sol = g.index[(g.bus.map(n.buses.country) == "DE") & g.carrier.str.startswith("solar")]
    print("model DE solar carriers / GW:", (g.loc[sol].groupby("carrier").p_nom.sum() / 1e3).round(1).to_dict())
    av = (n.get_switchable_as_dense("Generator", "p_max_pu")[sol] * g.loc[sol, "p_nom"]).sum(axis=1)
    av.rename("model_solar_avail").rename_axis("utc").round(1).to_csv(cache)
m = pd.read_csv(cache, index_col=0, parse_dates=True).model_solar_avail
a = pd.read_csv(HERE / "actual_de_2025_no_sep.csv", index_col=0, parse_dates=True)
df = pd.concat([m, a.Solar.rename("measured"), a.price], axis=1, join="inner").dropna()
train = ((df.index >= "2025-01-04") & (df.index < "2025-01-13")) | ((df.index >= "2025-06-21") & (df.index < "2025-06-30"))
ok = (df.price > 0) & ~train & (df.measured > 100)
mon = df[ok].groupby(df[ok].index.month)
tab = pd.DataFrame({"model TWh": mon.model_solar_avail.sum() / 1e6, "measured TWh": mon.measured.sum() / 1e6})
tab["ratio model/measured"] = tab["model TWh"] / tab["measured TWh"]
noon = df[ok & (df.index.hour.isin([10, 11, 12]))]
tab["ratio at noon (10-12 UTC)"] = noon.groupby(noon.index.month).apply(lambda x: x.model_solar_avail.sum() / x.measured.sum())
tab["model peak GW"] = df.groupby(df.index.month).model_solar_avail.max() / 1e3
tab["measured peak GW"] = df.groupby(df.index.month).measured.max() / 1e3
print(tab.round(2).to_string())
print("all months, positive-price hours, training weeks excluded: ratio %.2f" %
      (df[ok].model_solar_avail.sum() / df[ok].measured.sum()))
