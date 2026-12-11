"""Model available wind (after WP1) vs measured output + observed TSO curtailment, training weeks only."""
import sys, pandas as pd, pypsa
res = sys.argv[1]
meas = pd.read_csv("workshop/notes/wind/measured_de_2025.csv", index_col=0, parse_dates=True)
for wk in ["2025-01-06", "2025-06-23"]:
    n = pypsa.Network(f"{res}/backcast/weeks/{wk}/solved_market.nc")
    obs = pd.read_csv(f"data/backcast/observed/{wk}.csv", index_col=0, parse_dates=True)
    out = {}
    for name, carr in {"on": ["onwind"], "off": ["offwind-ac", "offwind-dc", "offwind-float"]}.items():
        gg = n.generators.index[n.generators.carrier.isin(carr) & (n.generators.bus.map(n.buses.country) == "DE")]
        out[f"model_avail_{name}"] = (n.get_switchable_as_dense("Generator", "p_max_pu")[gg] * n.generators.p_nom[gg]).sum(axis=1)
    df = pd.DataFrame(out)
    df.index = df.index.tz_localize("UTC") if df.index.tz is None else df.index
    m = meas.copy(); m.index = pd.to_datetime(m.index, utc=True)
    o = obs[["curtailment_mw"]].copy(); o.index = pd.to_datetime(o.index, utc=True)
    df = df.join(m, how="inner").join(o, how="left")
    df = df[df.index >= pd.Timestamp(wk, tz="UTC")]
    print(wk, "columns:", list(m.columns))
    day = df.resample("D").mean() / 1e3
    print(day.round(1).to_string())
