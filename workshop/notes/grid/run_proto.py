"""Run the WP4.5 prototype for one week: re-solve the grid variant with keep_market_trade, score it
against the reference market run of the same results folder. Writes nothing into results/.

usage (from repo root, through the queue lock):
  flock ~/agent-hub/locks/snakemake.lock .pixi/envs/default/bin/python workshop/notes/grid/run_proto.py \
      <monday> <configfile> [<configfile> ...]
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
import pypsa

from scripts._helpers import mock_snakemake
from scripts.backcast.compute_metrics import curtailment
from scripts.backcast.common import week_window
from scripts.backcast.solve_week import cut_week, drop_unused, load_function, prepare_dispatch
import wp45

week, configfiles = sys.argv[1], sys.argv[2:]
sm = mock_snakemake("solve_week", week=week, variant="grid", configfiles=configfiles)
cfg, p = sm.config, sm.params
res = Path(sm.output.network).parent.parent.parent  # results/<run>/backcast
out = Path(f"workshop/notes/grid/proto/{cfg['run']['name']}") / os.environ.get("WP45_MODE", "border")
out.mkdir(parents=True, exist_ok=True)

n = pypsa.Network(sm.input.network)
cut_week(n, week, p.lead_in_days, p.timezone)
prepare_dispatch(n, p.load_shedding_cost)
load_function(sm.input.calibration, "calibrate")(n, "grid", cfg)
wp45.keep_market_trade(n, "grid", cfg)
MODE = os.environ.get("WP45_MODE", "border")  # "border": per neighbour; "net": DE-LU net position only
if MODE == "net":
    n._market_trade = n._market_trade.sum(axis=1).to_frame("net")
elif MODE == "zones":
    n._market_trade = pd.DataFrame(columns=["zones"])
drop_unused(n)
hook = load_function(sm.input.custom_extra_functionality, "custom_extra_functionality")


def extra(nn, sns):
    hook(nn, sns, None)
    wp45.add_market_trade(nn, sns)


s = p.solving
status, cond = n.optimize(solver_name=s["solver"]["name"],
                          solver_options=s["solver_options"][s["solver"]["options"]],
                          transmission_losses=s["options"]["transmission_losses"], extra_functionality=extra)
assert status == "ok", (status, cond)
slack = [v for v in n.model.variables if v.startswith("trade-slack")]
print("trade slack GWh:", round(sum(float(n.model.variables[v].solution.sum()) for v in slack) / 1e3, 2))
target = n._market_trade
del n._market_trade
if hasattr(n, "_market_zones"):
    del n._market_zones
n.export_to_netcdf(out / f"solved_grid_{week}.nc")

market = pypsa.Network(res / f"weeks/{week}/solved_market.nc")
ref_grid = pypsa.Network(res / f"weeks/{week}/solved_grid.nc")
_, start, end = week_window(week, p.lead_in_days, p.timezone)
sns = n.snapshots[(n.snapshots >= start) & (n.snapshots < end)]
carr = cfg["backcast"]["curtailment_carriers"]
cm = curtailment(market, "DE", carr)
obs = pd.read_csv(f"data/backcast/observed/{week}.csv", index_col="time_utc", parse_dates=True).curtailment_mw
day = pd.Index(sns).tz_localize("UTC").tz_convert(p.timezone).date
rows = {}
for name, g in (("reference", ref_grid), ("keep trade", n)):
    c = (curtailment(g, "DE", carr) - cm).clip(lower=0).loc[sns]
    d = c.groupby(day).sum() / 1e3
    o = obs.reindex(sns).groupby(day).sum() / 1e3
    rows[name] = {"curt_GWh": c.sum() / 1e3, "obs_GWh": o.sum(), "daily_MAE": (d - o).abs().mean(),
                  "daily_corr": d.corr(o), "load_shed_MWh": g.generators_t.p.filter(like="load shedding").sum().sum()}
    print(name, "daily GWh:", d.round(0).tolist(), "observed:", o.round(0).tolist())
print(pd.DataFrame(rows).T.round(2))
pd.DataFrame(rows).T.round(2).to_csv(out / f"scores_{week}.csv")
