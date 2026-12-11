"""WP4.5 prototype: the grid run keeps the market's cross-border trade (redispatch from the market schedule).

Reason, valid for any week: German TSOs redispatch after the day-ahead auction. The scheduled exchange
with each neighbour is fixed by then; congestion inside Germany has to be relieved by German plants
(and curtailment), not by re-routing trade. The unchanged grid run re-optimises all of Europe from
scratch, so it can shift up to several GW of exchange to avoid German congestion (diagnosis:
workshop/notes/grid/README.md).

Implementation: in the grid variant, solve the market version of the same network first (same
calibrate() result, zone merged as in solve_week.py, same constraint hook), then pin DE-LU's net
exchange with every neighbouring country in the grid run to the market result, hour by hour. Soft
(slack at TRADE_SLACK_COST) so a week stays solvable when line limits make a market exchange
physically impossible; slack use is printed.
"""

import importlib.util
import logging
from pathlib import Path

import pandas as pd
import pypsa

logger = logging.getLogger(__name__)

DE_LU = ["DE", "LU"]
TRADE_SLACK_COST = 1000.0  # EUR/MWh, above any redispatch cost, below load shedding


def _load(path: str, name: str):
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, name)


def border_exchange(n: pypsa.Network) -> pd.DataFrame:
    """Net export of DE-LU to each neighbouring country, MW, from a solved network (lines + links)."""
    c = n.buses.country
    out = {}
    for comp, col in (("Line", "p0"), ("Link", "p0")):
        df = n.static(comp)
        c0, c1 = df.bus0.map(c), df.bus1.map(c)
        flows = n.dynamic(comp)[col]
        for nb in sorted(set(c0[c1.isin(DE_LU)]).union(c1[c0.isin(DE_LU)]) - set(DE_LU)):
            o = df.index[c0.isin(DE_LU) & (c1 == nb)]
            i = df.index[c1.isin(DE_LU) & (c0 == nb)]
            s = flows.reindex(columns=o).sum(axis=1) - flows.reindex(columns=i).sum(axis=1)
            out[nb] = out.get(nb, 0) + s
    return pd.DataFrame(out)


def zone_net_positions(n: pypsa.Network) -> pd.DataFrame:
    """Net export of every zone (country; DE and LU as one zone "DE"), MW, from a solved network."""
    z = n.buses.country.replace({"LU": "DE"})
    out = {}
    for comp in ("Line", "Link"):
        df = n.static(comp)
        z0, z1 = df.bus0.map(z), df.bus1.map(z)
        cross = df.index[z0 != z1]
        flows = n.dynamic(comp)["p0"].reindex(columns=cross).fillna(0)
        for zone in sorted(set(z0[cross]) | set(z1[cross])):
            o = cross[z0[cross] == zone]
            i = cross[z1[cross] == zone]
            out[zone] = out.get(zone, 0) + flows[o].sum(axis=1) - flows[i].sum(axis=1)
    return pd.DataFrame(out)


def add_zone_positions(n: pypsa.Network, snapshots, target: pd.DataFrame) -> list:
    """Soft constraint: every zone's net export in the grid run equals its market net position."""
    import xarray as xr

    m = n.model
    z = n.buses.country.replace({"LU": "DE"})
    slack_terms = []
    for zone in target.columns:
        expr = 0
        for comp, var in (("Line", "Line-s"), ("Link", "Link-p")):
            df = n.static(comp)
            z0, z1 = df.bus0.map(z), df.bus1.map(z)
            o = list(df.index[(z0 == zone) & (z1 != zone)])
            i = list(df.index[(z1 == zone) & (z0 != zone)])
            if o:
                expr = expr + m.variables[var].sel(name=o).sum("name")
            if i:
                expr = expr - m.variables[var].sel(name=i).sum("name")
        if isinstance(expr, int):
            continue
        tgt = xr.DataArray(target[zone].reindex(snapshots).values, coords={"snapshot": snapshots})
        up = m.add_variables(lower=0, coords=[snapshots], name=f"trade-slack-up-zone-{zone}")
        dn = m.add_variables(lower=0, coords=[snapshots], name=f"trade-slack-dn-zone-{zone}")
        m.add_constraints(expr + up - dn == tgt, name=f"market-position-{zone}")
        slack_terms += [up.sum(), dn.sum()]
    return slack_terms


def keep_market_trade(n: pypsa.Network, variant: str, config: dict) -> None:
    """Grid variant only: solve the market version and remember its border exchange on n."""
    if variant != "grid":
        return
    from scripts.backcast.solve_week import drop_unused, merge_price_zone

    m = n.copy()
    drop_unused(m)
    merge_price_zone(m, config["backcast"]["price_zone"])
    hook_path = config["solving"]["options"].get("custom_extra_functionality")
    hook = _load(hook_path, "custom_extra_functionality") if hook_path else None
    solving = config["solving"]
    status, cond = m.optimize(
        solver_name=solving["solver"]["name"],
        solver_options=solving["solver_options"][solving["solver"]["options"]],
        transmission_losses=solving["options"]["transmission_losses"],
        extra_functionality=(lambda mm, sns: hook(mm, sns, None)) if hook else None,
    )
    if status != "ok":
        raise RuntimeError(f"market pre-solve for keep_market_trade failed: {status}, {cond}")
    target = border_exchange(m)
    n._market_zones = zone_net_positions(m)  # used in mode "zones"
    n._market_trade = target  # plain attribute: read by add_market_trade(), not written to the .nc
    print(f"keep_market_trade: DE-LU net export from market pre-solve, mean {target.sum(axis=1).mean():.0f} MW, "
          f"per border {target.mean().round(0).to_dict()}", flush=True)


def add_market_trade(n: pypsa.Network, snapshots) -> None:
    """extra_functionality part: pin DE-LU's net exchange per neighbour to the market result (soft)."""
    target = getattr(n, "_market_trade", None)
    if target is None:
        return
    import xarray as xr

    m = n.model
    c = n.buses.country
    if list(target.columns) == ["zones"]:
        for t in add_zone_positions(n, snapshots, n._market_zones):
            m.objective = m.objective + TRADE_SLACK_COST * t
        print(f"market net position pinned for zones {list(n._market_zones.columns)}", flush=True)
        return
    slack_terms = []
    net_only = list(target.columns) == ["net"]
    borders = sorted(set(c) - set(DE_LU)) if net_only else list(target.columns)
    total = 0
    for nb in borders:
        expr = 0
        for comp, var in (("Line", "Line-s"), ("Link", "Link-p")):
            df = n.static(comp)
            c0, c1 = df.bus0.map(c), df.bus1.map(c)
            o = list(df.index[c0.isin(DE_LU) & (c1 == nb)])
            i = list(df.index[c1.isin(DE_LU) & (c0 == nb)])
            if o:
                expr = expr + m.variables[var].sel(name=o).sum("name")
            if i:
                expr = expr - m.variables[var].sel(name=i).sum("name")
        if isinstance(expr, int):
            continue
        if net_only:
            total = total + expr
            continue
        tgt = xr.DataArray(target[nb].reindex(snapshots).values, coords={"snapshot": snapshots})
        up = m.add_variables(lower=0, coords=[snapshots], name=f"trade-slack-up-{nb}")
        dn = m.add_variables(lower=0, coords=[snapshots], name=f"trade-slack-dn-{nb}")
        m.add_constraints(expr + up - dn == tgt, name=f"market-trade-{nb}")
        slack_terms += [up.sum(), dn.sum()]
    if net_only:
        tgt = xr.DataArray(target["net"].reindex(snapshots).values, coords={"snapshot": snapshots})
        up = m.add_variables(lower=0, coords=[snapshots], name="trade-slack-up-net")
        dn = m.add_variables(lower=0, coords=[snapshots], name="trade-slack-dn-net")
        m.add_constraints(total + up - dn == tgt, name="market-trade-net")
        slack_terms += [up.sum(), dn.sum()]
    for t in slack_terms:
        m.objective = m.objective + TRADE_SLACK_COST * t
    print(f"market trade pinned on {len(target.columns)} borders", flush=True)
