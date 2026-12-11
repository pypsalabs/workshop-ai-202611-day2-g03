# SPDX-FileCopyrightText: : 2023- The PyPSA-Eur Authors
#
# SPDX-License-Identifier: MIT

"""
Workshop hook, run after the model is built and before it is solved.

Both changes keep the optimisation problem the same; they only cut the memory
the solve needs, so it fits on laptops with 8 GB:

1. PyPSA writes the limits of every fixed-capacity component as two
   one-variable constraints per snapshot (``<Component>-fix-<attr>-lower/upper``).
   Here they become bounds on the variable itself, which removes about half of
   the rows the solver has to load. The shadow prices of these limits
   (``mu_lower``/``mu_upper`` of fixed components) are no longer reported.
2. The LP file handed to the solver goes next to the results instead of /tmp,
   which on many Linux systems lives in RAM.
"""

from pathlib import Path

import numpy as np
import xarray as xr


def fix_constraints_to_bounds(m):
    """Turn single-variable '-fix-' constraints into variable bounds; return rows moved."""
    moved = 0
    for name in [k for k in m.constraints if "-fix-" in k]:
        comp, rest = name.split("-fix-", 1)
        attr, side = rest.rsplit("-", 1)
        vname = f"{comp}-{attr}"
        d = m.constraints[name].data
        if vname not in m.variables or d.sizes.get("_term", 1) != 1:
            continue  # e.g. lines with losses (p - loss): keep as constraints
        if not bool(((d.coeffs == 1) | (d.labels == -1)).all()):
            continue
        var = m.variables[vname]
        rhs = d.rhs.where(d.labels != -1)  # NaN where the constraint is masked
        if side == "lower":
            cur = var.lower
            rhs = rhs.reindex_like(cur)
            var.lower = xr.where(rhs.isnull(), cur, np.maximum(cur, rhs)).transpose(
                *cur.dims
            )
        else:
            cur = var.upper
            rhs = rhs.reindex_like(cur)
            var.upper = xr.where(rhs.isnull(), cur, np.minimum(cur, rhs)).transpose(
                *cur.dims
            )
        moved += int((d.labels != -1).sum())
        m.remove_constraints(name)
    return moved


def custom_extra_functionality(n, snapshots, snakemake):
    """Keep the memory steps below; add your own constraints after them."""
    m = n.model
    rows = m.constraints.ncons
    moved = fix_constraints_to_bounds(m)
    print(f"Moved {moved:,} of {rows:,} rows to variable bounds", flush=True)

    if snakemake is not None:
        solver_dir = Path(snakemake.output[0]).parent.parent / "solver_tmp"
        solver_dir.mkdir(parents=True, exist_ok=True)
        m._solver_dir = solver_dir

    # Your own constraints go here, e.g. m.add_constraints(...).

    add_core_net_position_limit(n, snapshots)
    add_border_limits(n, m)
    add_reservoir_min_end_soc(n, m, snapshots)
    add_market_positions(n, m, snapshots)
    add_res_market_cap(n, m, snapshots)  # test A (u06); no-op unless calibrate() sets n._res_cap


# Core flow-based bidding zones that DE-LU trades with over AC lines; DK and CH are outside Core and keep
# their line limits, ALEGrO (BE-DE DC) is a separate hub in Core and is not part of DE-LU's net position.
CORE_NEIGHBOURS = ["AT", "BE", "CZ", "FR", "NL", "PL"]
DE_LU = ["DE", "LU"]


def add_core_net_position_limit(n, snapshots):
    """WP3: keep DE-LU's net export to Core within the flow-based domain published before the auction.

    calibrate() (workshop/calibration.py, core_net_position_limits) puts the path of the hourly limits in
    n.meta["core_net_position_file"]; nothing happens if it is missing.
    """
    import pandas as pd

    path = n.meta.get("core_net_position_file") if isinstance(n.meta, dict) else None
    if not path:
        return
    lim = pd.read_csv(path, index_col=0, parse_dates=True)
    lim = lim.reindex(lim.index.union(snapshots)).interpolate().ffill().bfill().loc[snapshots]
    m = n.model
    c = n.buses.country
    c0, c1 = n.lines.bus0.map(c), n.lines.bus1.map(c)
    out = n.lines.index[c0.isin(DE_LU) & c1.isin(CORE_NEIGHBOURS)]
    inn = n.lines.index[c1.isin(DE_LU) & c0.isin(CORE_NEIGHBOURS)]
    s = m.variables["Line-s"]
    export = s.sel(name=list(out)).sum("name") - s.sel(name=list(inn)).sum("name")
    lo = xr.DataArray(lim.min_de.values, coords={"snapshot": snapshots})
    hi = xr.DataArray(lim.max_de.values, coords={"snapshot": snapshots})
    m.add_constraints(export <= hi, name="core-net-position-max")
    m.add_constraints(export >= lo, name="core-net-position-min")
    print(f"Core net position of DE-LU limited to [{lim.min_de.mean():.0f}, {lim.max_de.mean():.0f}] MW on "
          f"average over {len(out) + len(inn)} lines", flush=True)


def add_border_limits(n, m):
    """WP-X: limit DE-LU's net exchange with single non-Core neighbours (limits set in calibrate(), MW).

    Sum over all lines and links between a DE/LU bus and a bus of the neighbour, positive = export.
    Written after the exchange agent's version (worktree agent/exchange).
    """
    limits = n.meta.get("border_limits", {}) if isinstance(n.meta, dict) else {}
    if not limits:
        return
    country = n.buses.country
    for cc, (exp, imp) in limits.items():
        terms = []
        for c, var in (("Line", "Line-s"), ("Link", "Link-p")):
            st = n.static(c)
            if st.empty or var not in m.variables:
                continue
            c0, c1 = st.bus0.map(country), st.bus1.map(country)
            out = st.index[c0.isin(DE_LU) & (c1 == cc)]
            inn = st.index[(c0 == cc) & c1.isin(DE_LU)]
            v = m.variables[var]
            if len(out):
                terms.append(v.sel(name=list(out)).sum("name"))
            if len(inn):
                terms.append(-1 * v.sel(name=list(inn)).sum("name"))
        if not terms:
            continue
        lhs = sum(terms[1:], terms[0])
        m.add_constraints(lhs <= exp, name=f"border-export-DE-{cc}")
        m.add_constraints(lhs >= -imp, name=f"border-import-DE-{cc}")
    print(f"Border trade limits on DE<->{sorted(limits)}", flush=True)


def add_reservoir_min_end_soc(n, m, snapshots):
    """WP3: reservoirs release at most their weekly budget (calibrate(): reservoir_release_budget)."""
    target = n.meta.get("reservoir_min_end_soc", {}) if isinstance(n.meta, dict) else {}
    if not target:
        return
    units = [u for u in target if u in n.storage_units.index]
    soc = m.variables["StorageUnit-state_of_charge"].sel(snapshot=snapshots[-1], name=units)
    lo = xr.DataArray([target[u] for u in units], coords={"name": units})
    m.add_constraints(soc >= lo, name="reservoir-min-end-soc")
    print(f"reservoir end-of-window lower bound on {len(units)} units", flush=True)


MARKET_POSITION_SLACK_COST = 1000.0  # EUR/MWh: above any redispatch cost, below load shedding


def add_market_positions(n, m, snapshots):
    """WP4.5a: every zone's net export in the grid run equals its market net position (soft).

    Targets come from calibrate() (keep_market_positions) as the plain attribute n._market_zones.
    """
    target = getattr(n, "_market_zones", None)
    if target is None:
        return
    z = n.buses.country.replace({"LU": "DE"})
    zones = []
    for zone in target.columns:
        terms = []
        for comp, var in (("Line", "Line-s"), ("Link", "Link-p")):
            df = n.static(comp)
            if df.empty or var not in m.variables:
                continue
            z0, z1 = df.bus0.map(z), df.bus1.map(z)
            o = list(df.index[(z0 == zone) & (z1 != zone)])
            i = list(df.index[(z1 == zone) & (z0 != zone)])
            if o:
                terms.append(m.variables[var].sel(name=o).sum("name"))
            if i:
                terms.append(-1 * m.variables[var].sel(name=i).sum("name"))
        if not terms:
            continue
        expr = sum(terms[1:], terms[0])
        tgt = xr.DataArray(target[zone].reindex(snapshots).values, coords={"snapshot": snapshots})
        up = m.add_variables(lower=0, coords=[snapshots], name=f"position-slack-up-{zone}")
        dn = m.add_variables(lower=0, coords=[snapshots], name=f"position-slack-dn-{zone}")
        m.add_constraints(expr + up - dn == tgt, name=f"market-position-{zone}")
        m.objective = m.objective + MARKET_POSITION_SLACK_COST * (up.sum() + dn.sum())
        zones.append(zone)
    print(f"market net position pinned (soft) for zones {zones}", flush=True)


def add_res_market_cap(n, m, snapshots):
    """Test A (u06): in the grid run, German RES may not produce more than they sold in the market pre-solve.

    The cap comes from calibrate() (cap_res_at_market_schedule) as the plain attribute n._res_cap (MW).
    Set as an upper variable bound, no extra rows.
    """
    cap = getattr(n, "_res_cap", None)
    if cap is None:
        return
    var = m.variables["Generator-p"]
    names = [g for g in cap.columns if g in var.indexes["name"]]
    cur = var.upper
    new = xr.DataArray(cap.loc[snapshots, names].values, coords={"snapshot": snapshots, "name": names},
                       dims=["snapshot", "name"]).reindex_like(cur)
    var.upper = xr.where(new.isnull(), cur, np.minimum(cur, new)).transpose(*cur.dims)
    print(f"add_res_market_cap: {len(names)} German RES bounded by the market schedule", flush=True)
