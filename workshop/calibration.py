# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Your calibration of the 2025 backcast.

``calibrate`` is called by ``scripts/backcast/solve_week.py`` for every week
and for both variants, after the week has been cut out of the 2025 network and
before it is solved. Change the network ``n`` in place.

Your predictions for the test week (15 to 21 September 2025) are made with
this function too, so write changes that hold for any week of 2025. Changes
tuned to the observed prices or curtailment of the two training weeks fit
those weeks and not the test week.

Changes that need the full workflow (for example another number of nodes) go
into a config file instead; see workshop/BACKCAST.md.

Sections (one helper per work package, see workshop/PLAN.md):
- WP1 wind: offshore capacity to the real farm clusters, wind availability curves.
- WP2 fuel and CO2 prices: monthly 2025 market prices instead of flat defaults.
- WP3 Nordic hydro water value (only with config/config.nordic.yaml, where NO and SE are modelled),
  and the same rule for the Alpine and French reservoirs (AT, CH, FR); a weekly release budget for these.
- WP-X neighbours: monthly nuclear availability and must-run in FR, BE, CH, CZ from 2024 output;
  trade limits on the non-Core borders DK and CH from the 2024 scheduled exchange.
- WP3 price shape: German thermal availability and must-run floors from 2024 output; lignite at its
  short-run fuel cost; DE-LU net position within the Core flow-based domain published before the auction.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pypsa

# ---------------------------------------------------------------------------------------------------
# WP1 wind. Derivation and figures: workshop/notes/wind/ (build_measured.py, diag_wind.py, fit_wind.py)
# ---------------------------------------------------------------------------------------------------

# German offshore wind farms in operation at the start of 2025, MW, by the model node whose offshore
# region contains them (workshop/notes/wind/offshore_clusters_de.csv). Used as shares of the model's
# German total. As built, PyPSA-Eur put 78 % of the capacity at Baltic nodes; really it is about 18 %.
OFFSHORE_CLUSTERS_DE = {
    "DE0 36AC": 4985,  # North Sea, Borkum/Norderney (DolWin/BorWin)
    "DE0 44AC": 2091,  # North Sea, Helgoland/Sylt (HelWin/SylWin)
    "DE0 18AC": 111,   # North Sea, Weser/Elbe (Nordergruende)
    "DE0 37AC": 1211,  # Baltic, east of Ruegen (Wikinger, Arkona, Baltic Eagle)
    "DE0 62AC": 336,   # Baltic, Darss (EnBW Baltic 1+2)
}
# Position (lon, lat) of these nodes in the reference model (de-backcast-2025). Node names depend on the
# clustering (another set of countries renumbers them, e.g. "DE1 14AC"), so relocate_offshore() takes the
# German offshore node nearest to each position. In the reference model that is the named node itself.
OFFSHORE_NODE_XY = {
    "DE0 36AC": (8.0216, 53.4371),
    "DE0 44AC": (9.3624, 53.8000),
    "DE0 18AC": (8.5191, 53.1351),
    "DE0 37AC": (13.2995, 53.9142),
    "DE0 62AC": (12.2044, 54.0088),
}

# Availability curves applied to each German wind generator's hourly p_max_pu. Fitted once on the
# whole of 2025 without September (measured output, Energy-Charts) plus the share curtailed for
# congestion in 2024 (BNetzA/SMARD: onshore 3 %, offshore 15 %), so the grid run can still curtail.
# Not fitted to the training weeks.
# Onshore: y = ymax (1 - exp(-(x/c)^p)): a little more at low wind, peaks capped (0.95 -> 0.69).
ONWIND_CURVE = (0.756, 0.463, 1.119)  # ymax, c, p
# Offshore: y = ymax tanh(a x / ymax): derate for wakes/outages, gentle cap; mean CF 0.50 -> 0.38.
OFFWIND_CURVE = (0.839, 1.000)  # a, ymax


def _german(n: pypsa.Network, carriers) -> "pd.Index":  # noqa: F821
    g = n.generators
    return g.index[(g.bus.map(n.buses.country) == "DE") & g.carrier.isin(carriers)]


def relocate_offshore(n: pypsa.Network) -> None:
    """Spread German offshore capacity over the nodes of the real farm clusters, keeping the total."""
    off = _german(n, ["offwind-ac", "offwind-dc", "offwind-float"])
    total = n.generators.loc[off, "p_nom"].sum()
    built = n.generators.loc[off].groupby("bus").p_nom.sum()
    built = built[built > 0]
    xy = n.buses.loc[built.index, ["x", "y"]]
    share = {}
    for name, mw in OFFSHORE_CLUSTERS_DE.items():
        x, y = OFFSHORE_NODE_XY[name]
        dist = np.hypot(xy.x - x, xy.y - y)
        if dist.min() > 0.3:  # degrees, about 20-30 km: no offshore node near this farm cluster
            raise ValueError(f"no offshore generator near {name} ({x}, {y})")
        bus = dist.idxmin()
        share[bus] = share.get(bus, 0.0) + mw / sum(OFFSHORE_CLUSTERS_DE.values())
    for gen in off:
        bus = n.generators.at[gen, "bus"]
        f = share.get(bus, 0.0) * total / built[bus] if bus in built.index else 0.0
        for attr in ("p_nom", "p_nom_min", "p_nom_max"):
            if np.isfinite(n.generators.at[gen, attr]):
                n.generators.at[gen, attr] *= f


def wind_availability(n: pypsa.Network) -> None:
    """Map German wind p_max_pu through the fitted availability curves."""
    pm = n.generators_t.p_max_pu
    on = _german(n, ["onwind"]).intersection(pm.columns)
    ymax, c, p = ONWIND_CURVE
    # Onshore curve dropped in step 5f (WP1 re-test, rule agreed in PLAN.md): worse in both training weeks.
    # It was fitted on measured output, which lacks DSO curtailment and reductions at negative prices in
    # strong-wind hours, so it removed exactly the peaks the model has to curtail. Kept for reference:
    # pm[on] = ymax * (1 - np.exp(-np.power(pm[on].clip(lower=0) / c, p)))
    off = _german(n, ["offwind-ac", "offwind-dc", "offwind-float"]).intersection(pm.columns)
    a, ymax = OFFWIND_CURVE
    pm[off] = ymax * np.tanh(a * pm[off].clip(lower=0) / ymax)


# ---------------------------------------------------------------------------------------------------
# Step 6h (u06): solar availability. Derivation: workshop/notes/solar/ (fetch_solar_2025.py, compare_solar.py)
# ---------------------------------------------------------------------------------------------------

# Model solar (109.5 GW, atlite profiles) offered 1.5-2.5x the measured German public net solar generation in
# every month of 2025, with peaks of 87 GW against 50 GW measured. Structural reasons: capacity counted in DC
# kWp above inverter ratings, east/west and flat roofs, shading and snow, self-consumption not in the public
# load. Factor per month = measured / model energy over hours with a positive day-ahead price (no economic
# curtailment), 2025 without September and without the two training weeks. September has no data on purpose
# (test week): mean of August and October. Same approach as the WP1 wind curves.
SOLAR_FACTOR = {1: 0.443, 2: 0.468, 3: 0.529, 4: 0.614, 5: 0.668, 6: 0.677, 7: 0.651, 8: 0.622, 9: 0.614,
                10: 0.606, 11: 0.465, 12: 0.398}


def solar_availability(n: pypsa.Network) -> None:
    """Scale German solar p_max_pu by the monthly 2025 factor (measured over model). Call before eeg_bidding()."""
    gens = _german(n, ["solar", "solar-hsat", "solar rooftop"])
    if gens.empty:
        return
    f = pd.Series(SOLAR_FACTOR).reindex(n.snapshots.month).values
    pm = n.get_switchable_as_dense("Generator", "p_max_pu")[gens].mul(f, axis=0)
    n.generators_t.p_max_pu = pd.concat([n.generators_t.p_max_pu.drop(columns=gens, errors="ignore"), pm], axis=1)
    print(f"solar_availability: {len(gens)} German solar generators scaled by {f.min():.2f}-{f.max():.2f}",
          flush=True)


# ---------------------------------------------------------------------------------------------------
# WP2 fuel and CO2 prices
# ---------------------------------------------------------------------------------------------------

# Monthly market prices of 2025, nominal. Fuel and CO2 prices are known before the day-ahead auction,
# so they may be used for any week (AGENTS.md). Sources:
# - gas (TTF, USD/MMBtu), coal (South African, USD/t), Brent (USD/bbl): World Bank Pink Sheet,
#   data/worldbank_commodity_prices/archive/jan-2026/CMO-Historical-Data-Monthly.xlsx; the same series
#   PyPSA-Eur's dynamic_fuel_price uses (scripts/build_monthly_prices.py).
# - USD per EUR: ECB monthly average reference rate (EXR.M.USD.EUR.SP00.A).
# - EUA (EUR/t): mean of the EU ETS primary auctions of the month,
#   data/instrat_co2_prices/primary/unknown/prices_eu_ets_all.csv.
# month: (gas USD/MMBtu, coal USD/t, Brent USD/bbl, USD per EUR, EUA EUR/t)
MARKET_PRICES_2025 = {
    1: (14.664, 103.28, 79.206, 1.0354, 75.90),
    2: (15.341, 100.41, 75.157, 1.0413, 75.72),
    3: (13.235, 97.99, 72.574, 1.0807, 68.76),
    4: (11.590, 95.56, 67.745, 1.1214, 64.21),
    5: (11.663, 94.33, 64.206, 1.1278, 70.52),
    6: (12.367, 93.78, 71.450, 1.1516, 72.12),
    7: (11.621, 93.64, 70.951, 1.1677, 69.99),
    8: (11.148, 93.29, 68.203, 1.1631, 70.96),
    9: (11.116, 92.27, 67.951, 1.1732, 75.46),
    10: (10.888, 91.58, 64.651, 1.1630, 77.92),
    11: (10.420, 91.55, 63.609, 1.1560, 80.70),
    12: (9.483, 90.88, 62.720, 1.1709, 82.74),
}
# Unit conversions as in scripts/build_monthly_prices.py.
MMBTU_PER_MWH, T_COAL_PER_MWH, BBL_PER_MWH = 3.41214, 0.1433, 0.5883
# What the baseline marginal costs contain, EUR/MWh_th and EUR/t
# (resources/de-backcast-2025/costs_2025_processed.csv, costs: emission_prices in the config).
BASE_FUEL = {"gas": 42.9003, "coal": 7.8202, "oil": 43.0008}
FUEL_OF_CARRIER = {"CCGT": "gas", "OCGT": "gas", "coal": "coal", "oil": "oil"}  # lignite: no market price


def monthly_fuel_prices() -> pd.DataFrame:
    """Fuel prices in EUR/MWh_th and CO2 price in EUR/t, by month of 2025."""
    p = pd.DataFrame(MARKET_PRICES_2025, index=["gas", "coal", "oil", "usd_per_eur", "co2"]).T
    return pd.DataFrame({
        "gas": p.gas * MMBTU_PER_MWH / p.usd_per_eur,
        "coal": p.coal * T_COAL_PER_MWH / p.usd_per_eur,
        "oil": p.oil * BBL_PER_MWH / p.usd_per_eur,
        "co2": p.co2,
    })


def fuel_prices(n: pypsa.Network, config: dict) -> None:
    """Replace the flat fuel and CO2 prices in all generators' marginal costs by the monthly 2025 prices.

    Applies to every country (fuel and CO2 are traded Europe-wide). Each hour gets the prices of its month,
    so a week that spans two months is handled; the marginal cost becomes time-varying.
    """
    base_co2 = config["costs"]["emission_prices"]["co2"][2025]
    prices = monthly_fuel_prices().reindex(n.snapshots.month)
    prices.index = n.snapshots

    g = n.generators
    eff = g.efficiency
    co2 = g.carrier.map(n.carriers.co2_emissions).fillna(0.0)
    fuel = g.carrier.map(FUEL_OF_CARRIER)
    affected = g.index[(co2 > 0) | fuel.notna()]

    delta = pd.DataFrame(0.0, index=n.snapshots, columns=affected)
    for gen in affected:
        d = (prices.co2 - base_co2) * co2[gen]
        if pd.notna(fuel[gen]):
            d = d + prices[fuel[gen]] - BASE_FUEL[fuel[gen]]
        delta[gen] = d / eff[gen]

    mc_t = n.generators_t.marginal_cost
    static = g.loc[affected.difference(mc_t.columns), "marginal_cost"]
    new = delta.add(static, axis=1)
    old = affected.intersection(mc_t.columns)
    new[old] = mc_t[old] + delta[old]
    n.generators_t.marginal_cost = pd.concat([mc_t.drop(columns=old), new], axis=1)


# ---------------------------------------------------------------------------------------------------
# WP3 Nordic hydro water value (config/config.nordic.yaml). Derivation: workshop/notes/nordic/
# ---------------------------------------------------------------------------------------------------

# Daily mean day-ahead prices of NO2 and SE4 (Bundesnetzagentur | SMARD.de via Energy-Charts, CC BY 4.0),
# from 25 Nov 2024 up to 12 Sep 2025 only: the last day the test week's window needs. Nothing of the
# test week (15-21 Sep 2025) is in it.
NORDIC_PRICES = Path(__file__).parent / "notes/nordic/dayahead_daily_no2_se4.csv"
WATER_VALUE_ZONE = {"NO": "NO2", "SE": "SE4"}  # zone whose price stands for the country's reservoirs
WATER_VALUE_WINDOW_DAYS = 28
RESERVOIR_START_FILL = 0.5  # share of the energy capacity at the start of the window


def nordic_water_value(n: pypsa.Network, config: dict) -> None:
    """Let Norwegian and Swedish reservoirs dispatch at a water value instead of cyclically.

    A one-week solve with cyclic storage forces each reservoir to use exactly the inflow of that week.
    Real Nordic reservoirs shift water across seasons: drawn down in winter (inflow about half of the
    load), refilled by snowmelt in spring and summer. Cyclic, the model sheds load in Norway in January
    and dumps hydro at zero price in June.

    Instead: start half full, not cyclic, and offer at a water value: the mean day-ahead price of the
    zone over the 28 days before the first solved day. That price is known before the week's auctions,
    and the rule is the same for every week. Does nothing in a model without NO/SE reservoirs.
    """
    _reservoir_water_value(n, config, WATER_VALUE_ZONE, NORDIC_PRICES)


# Alpine and French reservoir hydro (AT, CH, FR: 24 GW with 600-800 h of storage) is the same case as the
# Nordic reservoirs: seasonal storage, filled by snowmelt in spring and summer, drawn down in winter. As
# built it is cyclic over the week at 0 EUR/MWh, so in June it releases the whole week's inflow as free
# peak power (about 17 GW in the evening) and caps the evening price. Same rule as the Nordic reservoirs.
# Daily mean day-ahead prices AT, CH, FR (Bundesnetzagentur | SMARD.de via Energy-Charts, CC BY 4.0),
# 25 Nov 2024 to 12 Sep 2025 only; nothing of the test week.
ALPINE_PRICES = Path(__file__).parent / "notes/hydro/dayahead_daily_at_ch_fr.csv"
ALPINE_WATER_VALUE_ZONE = {"AT": "AT", "CH": "CH", "FR": "FR"}


def alpine_water_value(n: pypsa.Network, config: dict) -> None:
    """Alpine and French reservoirs dispatch at a water value instead of cyclically (as the Nordic ones)."""
    _reservoir_water_value(n, config, ALPINE_WATER_VALUE_ZONE, ALPINE_PRICES)


def _reservoir_water_value(n: pypsa.Network, config: dict, zones: dict, price_file: Path) -> None:
    """Reservoirs of the given countries: start half full, not cyclic, offered at the mean day-ahead price
    of their zone over the 28 days before the first solved day."""
    su = n.storage_units
    country = su.bus.map(n.buses.country)
    hydro = su.index[(su.carrier == "hydro") & country.isin(list(zones))]
    if hydro.empty:
        return

    tz = config["backcast"]["timezone"]
    first_day = n.snapshots[0].tz_localize("UTC").tz_convert(tz).normalize().tz_localize(None)
    window = pd.date_range(end=first_day - pd.Timedelta(days=1), periods=WATER_VALUE_WINDOW_DAYS, freq="D")
    prices = pd.read_csv(price_file, index_col=0, parse_dates=True)
    missing = window.difference(prices.index)
    if len(missing):
        raise ValueError(
            f"{price_file.name} lacks {len(missing)} days of the water-value window "
            f"{window[0].date()}..{window[-1].date()}; extend it (never with days of the test week)."
        )
    value = prices.loc[window].mean()

    su.loc[hydro, "cyclic_state_of_charge"] = False
    su.loc[hydro, "state_of_charge_initial"] = RESERVOIR_START_FILL * su.loc[hydro, "max_hours"] * su.loc[hydro, "p_nom"]
    su.loc[hydro, "marginal_cost"] = country[hydro].map(zones).map(value)
    print(f"water value {sorted(zones)}: {value.round(1).to_dict()} EUR/MWh "
          f"({window[0].date()}..{window[-1].date()})", flush=True)


# Weekly release budget of the reservoirs that have a water value. With a water value alone, a half-full
# store of 600-2700 h is an unlimited supply at that price, which flattens the price at the water value (June
# evening ~70 EUR/MWh, observed 120-134). Real operators spread a year's inflow over the year, more in winter:
# here, in proportion to demand. Budget of the window = annual inflow x the window's share of annual demand,
# per country, split over the reservoirs by their inflow in the window. The store must end the window at
# least at start + inflow - budget (release at most the budget; water below the water value may stay). Annual 2025 inflow and demand, TWh, from the model's own inputs
# (workshop/notes/hydro/annual_totals.py): weather and load, not observed market outcomes.
RESERVOIR_ANNUAL = {
    "NO": (112.0, 137.0),
    "SE": (56.0, 129.5),
    "AT": (26.0, 59.2),
    "CH": (23.7, 62.3),
    "FR": (33.8, 434.7),
}


def reservoir_release_budget(n: pypsa.Network) -> None:
    """Water-valued reservoirs end the window at least at start + inflow - budget (lower bound, in the hook)."""
    su = n.storage_units
    country = su.bus.map(n.buses.country)
    hydro = su.index[(su.carrier == "hydro") & country.isin(list(RESERVOIR_ANNUAL)) & ~su.cyclic_state_of_charge]
    if hydro.empty:
        return
    w = n.snapshot_weightings.generators
    demand = n.loads_t.p_set.mul(w, axis=0).sum().groupby(n.loads.bus.map(n.buses.country)).sum() / 1e6
    inflow = n.storage_units_t.inflow.reindex(columns=hydro).fillna(0).mul(w, axis=0).sum()
    min_end = {}
    report = {}
    for c, (annual_inflow, annual_demand) in RESERVOIR_ANNUAL.items():
        units = hydro[country[hydro] == c]
        if units.empty or c not in demand:
            continue
        budget = annual_inflow * demand[c] / annual_demand * 1e6  # MWh in this window
        share = inflow[units] / inflow[units].sum() if inflow[units].sum() > 0 else su.loc[units, "p_nom"] / su.loc[units, "p_nom"].sum()
        cap = su.loc[units, "max_hours"] * su.loc[units, "p_nom"]
        end = (su.loc[units, "state_of_charge_initial"] + inflow[units] - budget * share).clip(lower=0, upper=cap)
        min_end.update(end.to_dict())
        report[c] = (round(budget / 1e3), round(inflow[units].sum() / 1e3))
    # lower bound on the last state of charge, added in data/custom_extra_functionality.py
    n.meta = dict(n.meta or {}, reservoir_min_end_soc=min_end)
    print(f"reservoir release budget, GWh (budget, inflow) in the window: {report}", flush=True)


# ---------------------------------------------------------------------------------------------------
# WP3 price shape. Derivation: workshop/notes/price/ (stats_2024.py, diagnostics in README.md)
# ---------------------------------------------------------------------------------------------------

# Share of installed German capacity that was on the market, from 2024 (the year before; no test-week
# information): the most each carrier delivered in the 50 hours of highest residual load of 2024 (the
# Nov/Dec Dunkelflaute, prices up to ~900 EUR/MWh, so every plant on the market ran), over installed.
# The rest is grid reserve, outages, and industrial plants serving their own site (not in the public load).
# Step 6d (u06): every 2024 hour divided by the capacity installed at that time (end-2023 before the closures of
# 31 March 2024, end-2024 after); 3a divided by the mean of both (lignite 0.946, coal 0.594, oil 0.294).
THERMAL_AVAILABILITY_DE = {"lignite": 0.901, "coal": 0.547, "gas": 0.485, "oil": 0.318, "biomass": 0.580}
# Must-run floor by month, share of installed: 5th percentile of 2024 hourly output in that month
# (heat-led CHP, industrial, inflexible units, EEG biomass that runs regardless of price).
# month: (lignite, coal, gas, oil, biomass)
MUST_RUN_DE = {  # step 6d: same capacity fix as above (workshop/notes/price/stats_2024.py)
    1: (0.185, 0.097, 0.089, 0.076, 0.466),
    2: (0.192, 0.093, 0.100, 0.076, 0.468),
    3: (0.184, 0.064, 0.075, 0.077, 0.469),
    4: (0.186, 0.055, 0.060, 0.090, 0.420),
    5: (0.217, 0.023, 0.044, 0.088, 0.412),
    6: (0.201, 0.030, 0.034, 0.085, 0.402),
    7: (0.219, 0.020, 0.033, 0.086, 0.392),
    8: (0.206, 0.022, 0.036, 0.099, 0.385),
    9: (0.231, 0.060, 0.042, 0.091, 0.403),
    10: (0.295, 0.062, 0.052, 0.064, 0.427),
    11: (0.315, 0.127, 0.096, 0.071, 0.451),
    12: (0.209, 0.106, 0.096, 0.084, 0.461),
}
GROUP_OF_CARRIER = {"lignite": "lignite", "coal": "coal", "CCGT": "gas", "OCGT": "gas", "oil": "oil",
                    "biomass": "biomass"}


def thermal_availability(n: pypsa.Network) -> None:
    """Cap German thermal output at the 2024 market availability and add monthly must-run floors.

    The floor of a group is put on its baseload carriers only (gas: CCGT, not OCGT), scaled so the group
    total matches. Each hour gets the floor of its month.
    """
    g = n.generators
    floors = pd.DataFrame(MUST_RUN_DE, index=["lignite", "coal", "gas", "oil", "biomass"]).T
    floors = floors.reindex(n.snapshots.month).set_axis(n.snapshots)
    pmax_t, pmin_t = {}, {}
    for group, avail in THERMAL_AVAILABILITY_DE.items():
        carriers = [c for c, grp in GROUP_OF_CARRIER.items() if grp == group]
        gens = _german(n, carriers)
        if gens.empty:
            continue
        runs = gens[(g.loc[gens, "carrier"] != "OCGT").values]
        scale = g.loc[gens, "p_nom"].sum() / g.loc[runs, "p_nom"].sum()
        for gen in gens:
            pmax_t[gen] = pd.Series(avail, index=n.snapshots)
            pmin_t[gen] = (floors[group] * scale).clip(upper=avail) if gen in runs else 0.0 * floors[group]
    for attr, new in (("p_max_pu", pmax_t), ("p_min_pu", pmin_t)):
        df = getattr(n.generators_t, attr)
        new = pd.DataFrame(new)
        setattr(n.generators_t, attr, pd.concat([df.drop(columns=new.columns, errors="ignore"), new], axis=1))


# Lignite has no market price: plants sit next to their mines. The cost data's 7.9423 EUR/MWh_th is in the
# range of full mining costs (3.3-13.5 incl. depreciation and capital, Agora/Forum Energii 2020); the
# dispatch decision only sees the variable mining cost, 3.1 EUR/MWh_th (DIW Data Documentation 92, 2017;
# literature range 1.4-6).
LIGNITE_FUEL = {"base": 7.9423, "short_run": 3.1}


def lignite_fuel_cost(n: pypsa.Network) -> None:
    """Price lignite fuel at its short-run mining cost instead of a full cost, in every country."""
    g = n.generators
    lig = g.index[g.carrier == "lignite"]
    delta = (LIGNITE_FUEL["short_run"] - LIGNITE_FUEL["base"]) / g.loc[lig, "efficiency"]
    mc_t = n.generators_t.marginal_cost
    in_t = lig.intersection(mc_t.columns)
    mc_t[in_t] = mc_t[in_t] + delta[in_t]
    rest = lig.difference(in_t)
    n.generators.loc[rest, "marginal_cost"] += delta[rest]


# Cross-border trade. The model's AC lines from DE-LU to its Core neighbours carry about 50 GW (70 % of
# rating), so it exported up to 20 GW (January) and 37 GW (June). In the market, trade is limited by the
# Core flow-based domain that JAO publishes before the day-ahead auction; its extreme DE-LU net positions
# (maxNetPos, hourly, typically -15 to +13 GW) are trade limits and may be used for any week (AGENTS.md).
# Data: data/backcast/jao/ (workshop/notes/price/fetch_jao_maxnetpos.py). The constraint itself is added
# in data/custom_extra_functionality.py (add_core_net_position_limit).
JAO_DIR = "data/backcast/jao"


def core_net_position_limits(n: pypsa.Network) -> None:
    """Point the solve to the hourly Core net-position limits of this week, if they are there."""
    from pathlib import Path

    for f in sorted(Path(JAO_DIR).glob("maxnetpos_de_*.csv")):
        idx = pd.read_csv(f, index_col=0, parse_dates=True).index
        # files are UTC days; snapshots start at local midnight (22:00 or 23:00 UTC the day before)
        if idx[0] <= n.snapshots[0] + pd.Timedelta("3h") and idx[-1] >= n.snapshots[-1] - pd.Timedelta("3h"):
            n.meta = dict(n.meta or {}, core_net_position_file=str(f))
            return
    print(f"WARNING: no JAO maxNetPos file covers {n.snapshots[0]}; cross-border trade only line-limited")


# ---------------------------------------------------------------------------------------------------
# WP-X neighbours: nuclear availability and must-run. Data: workshop/notes/neighbours/nuclear_2024.csv
# (hourly 2024 output, Energy-Charts, fetched by the exchange agent with fetch_2024.py). 2024 only.
# ---------------------------------------------------------------------------------------------------

# As built, neighbour nuclear has one flat availability (FR 47 GW all year) and p_min_pu = 0, so in June
# it offers 6 GW more than ever ran in June 2024 and backs off to 10 GW at noon to absorb German solar.
# Same rule as for the German thermal fleet (thermal_availability): availability = 99th percentile of the
# 2024 output in that month (planned maintenance is seasonal, EDF's outage plan is public before the
# auction), must-run = 5th percentile (FR modulates a few GW, BE/CH/CZ run flat). GW, month: (FR, BE, CH, CZ)
NUCLEAR_MAX_GW = {
    1: (51.4, 4.0, 3.0, 4.0), 2: (48.5, 3.9, 3.0, 3.5), 3: (43.4, 3.8, 3.0, 3.5), 4: (43.0, 3.5, 3.0, 3.9),
    5: (42.1, 3.8, 1.4, 2.9), 6: (40.8, 3.9, 2.8, 3.5), 7: (43.2, 3.9, 2.9, 3.4), 8: (43.3, 3.9, 2.9, 3.8),
    9: (42.3, 2.9, 3.0, 3.5), 10: (45.0, 2.9, 2.9, 3.5), 11: (49.7, 2.9, 3.0, 3.0), 12: (52.8, 4.0, 3.0, 4.0),
}
NUCLEAR_MIN_GW = {
    1: (43.3, 3.9, 3.0, 2.9), 2: (40.6, 3.8, 2.8, 2.4), 3: (30.7, 3.0, 2.9, 2.4), 4: (25.5, 2.5, 1.4, 2.7),
    5: (29.3, 2.4, 0.4, 2.4), 6: (28.3, 3.2, 1.3, 1.4), 7: (28.3, 3.8, 2.8, 2.4), 8: (30.1, 2.8, 2.4, 2.4),
    9: (30.6, 2.8, 2.6, 3.4), 10: (32.2, 2.9, 2.4, 2.4), 11: (40.5, 2.9, 2.9, 2.8), 12: (42.4, 2.9, 3.0, 2.9),
}
NUCLEAR_COUNTRIES = ["FR", "BE", "CH", "CZ"]


def neighbour_nuclear(n: pypsa.Network) -> None:
    """Monthly availability and must-run of neighbour nuclear from 2024 output, pro rata over p_nom."""
    g = n.generators
    country = g.bus.map(n.buses.country)
    months = n.snapshots.month
    hi = pd.DataFrame(NUCLEAR_MAX_GW, index=NUCLEAR_COUNTRIES).T.reindex(months).set_axis(n.snapshots) * 1e3
    lo = pd.DataFrame(NUCLEAR_MIN_GW, index=NUCLEAR_COUNTRIES).T.reindex(months).set_axis(n.snapshots) * 1e3
    pmax, pmin = {}, {}
    for cc in NUCLEAR_COUNTRIES:
        gens = g.index[(g.carrier == "nuclear") & (country == cc)]
        if gens.empty:
            continue
        cap = g.loc[gens, "p_nom"].sum()
        up = (hi[cc] / cap).clip(upper=1.0)
        down = (lo[cc] / cap).clip(upper=up)
        for gen in gens:
            pmax[gen], pmin[gen] = up, down
    if not pmax:
        return
    for attr, new in (("p_max_pu", pd.DataFrame(pmax)), ("p_min_pu", pd.DataFrame(pmin))):
        df = n.generators_t[attr]
        n.generators_t[attr] = pd.concat([df.drop(columns=new.columns, errors="ignore"), new], axis=1)


# Trade limits of the German borders outside Core, MW (export from DE-LU, import into DE-LU): 99th percentile
# of the 2024 hourly scheduled commercial exchange (Energy-Charts /cbet, workshop/notes/neighbours/
# cbet_de_2024.csv; values from the exchange agent). The model's border lines carry their physical rating
# (DE-DK 5.6 GW, DE-CH 14 GW), far above what the market may trade. The Core borders are limited by the JAO
# net position instead (core_net_position_limits). Both variants: redispatch keeps the scheduled exchange.
BORDER_LIMITS_DE = {"DK": (3420, 3400), "CH": (1400, 4000)}


def border_trade_limits(n: pypsa.Network) -> None:
    """Hand the DK and CH border limits to add_border_limits() in data/custom_extra_functionality.py."""
    n.meta = dict(n.meta or {}, border_limits={cc: list(v) for cc, v in BORDER_LIMITS_DE.items()})


# ---------------------------------------------------------------------------------------------------
# Step 6a: German waste incineration. Data: workshop/notes/price/actual_de_2024.csv ("Waste"), 2024 only.
# ---------------------------------------------------------------------------------------------------

# Waste plants burn what is delivered (gate fees pay for the fuel), so they run regardless of the power
# price: 2024 output was flat at 1.04 GW (P5 0.73, P99 1.30). As built the model has 3.1 GW at about
# 114 EUR/MWh, so in June it ran at 0.1 GW and in a January peak at 2.2 GW. Same rule as the German thermal
# fleet (thermal_availability, 3a): cap = most delivered in the 50 hours of highest residual load of 2024,
# floor = 5th percentile of 2024 output in that month. In GW, spread pro rata over p_nom (as neighbour_nuclear),
# because the installed waste capacity is not in the Energy-Charts data.
WASTE_MAX_GW = 1.16
WASTE_MIN_GW = {1: 0.52, 2: 0.99, 3: 0.79, 4: 0.54, 5: 0.85, 6: 0.66, 7: 1.03, 8: 0.78, 9: 0.96, 10: 0.90,
                11: 0.75, 12: 0.74}


def waste_must_run(n: pypsa.Network) -> None:
    """Cap German waste output at its 2024 market availability and add the monthly 2024 must-run floor."""
    gens = _german(n, ["waste"])
    if gens.empty:
        return
    cap = n.generators.loc[gens, "p_nom"].sum()
    up = pd.Series(min(WASTE_MAX_GW * 1e3 / cap, 1.0), index=n.snapshots)
    down = (pd.Series(WASTE_MIN_GW).reindex(n.snapshots.month).set_axis(n.snapshots) * 1e3 / cap).clip(upper=up)
    for attr, s in (("p_max_pu", up), ("p_min_pu", down)):
        new = pd.DataFrame({gen: s for gen in gens})
        df = n.generators_t[attr]
        n.generators_t[attr] = pd.concat([df.drop(columns=new.columns, errors="ignore"), new], axis=1)


# Step 6b: gas CHP floor by temperature. Derivation: workshop/notes/chp/ (README.md).
# Most German gas output in winter is heat-led CHP (district heating, industry). The flat monthly floor of 3a
# (5th percentile per month) fits the mildest day of a month, not a cold week. In 2024 the daily minimum of gas
# output rose with heating degree days; the floor is the 10th-percentile quantile regression of the daily
# minimum on HDD = max(0, 15 degC - daily mean temperature), temperature population-weighted over 14 cities
# (ERA5). Above 15 degC it equals the summer floor of 3a (about 1.2 GW). The temperature of the week comes from
# the model's own weather (data/backcast/temperature_de_2025.csv, from the cutout).
CHP_FLOOR_GW = {"base": 1.164, "per_hdd": 0.193, "t_base": 15.0}
TEMPERATURE_DE = Path(__file__).parents[1] / "data/backcast/temperature_de_2025.csv"


def chp_gas_floor(n: pypsa.Network) -> None:
    """Replace the monthly gas must-run floor of German CCGT by one that follows the daily temperature."""
    gens = _german(n, ["CCGT"])
    if gens.empty:
        return
    t = pd.read_csv(TEMPERATURE_DE, index_col=0, parse_dates=True).t_de
    days = n.snapshots.normalize()
    if not days.isin(t.index).all():
        raise ValueError(f"no temperature for {sorted(set(days.difference(t.index)))[:3]}")
    hdd = (CHP_FLOOR_GW["t_base"] - t.reindex(days).values).clip(min=0)
    floor_mw = (CHP_FLOOR_GW["base"] + CHP_FLOOR_GW["per_hdd"] * hdd) * 1e3
    pu = pd.Series(floor_mw / n.generators.loc[gens, "p_nom"].sum(), index=n.snapshots)
    pmax = n.get_switchable_as_dense("Generator", "p_max_pu")[gens]
    new = pd.DataFrame({gen: pu for gen in gens}).clip(upper=pmax)
    df = n.generators_t.p_min_pu
    n.generators_t.p_min_pu = pd.concat([df.drop(columns=new.columns, errors="ignore"), new], axis=1)
    print(f"Gas CHP floor in DE: {floor_mw.min() / 1e3:.1f}-{floor_mw.max() / 1e3:.1f} GW", flush=True)


# Step 6c: unit commitment of German lignite, hard coal and CCGT (linearised, solved as an LP).
# Without it a plant can drop from full load to zero in one hour at no cost, so the night price can never fall
# below the short-run cost of the marginal thermal unit, and the evening needs no start-ups. Parameters from
# PyPSA-Eur's own table data/unit_commitment.csv (minimum load, minimum up/down time, start-up cost per MW),
# not fitted to the training weeks. Its ramp limits are left out: the start-up ramp of lignite (0.4) is below
# its minimum load (0.5), so a unit could never start, and hourly steps make ramps a minor effect.
# The solve passes linearized_unit_commitment (solving: options:, true in config.default.yaml) to n.optimize().
UC_CARRIERS = ["lignite", "coal", "CCGT"]
UC_TABLE = Path(__file__).parents[1] / "data/unit_commitment.csv"
UC_ATTRS = ["p_min_pu", "min_up_time", "min_down_time", "start_up_cost"]


def unit_commitment(n: pypsa.Network) -> None:
    """Split German lignite, coal and CCGT into a fixed must-run part and a committable rest.

    With committable=True, p_min_pu means "minimum load while on", so the must-run floors of steps 3a/6b
    would be lost. The floor (p_min_pu as set before) goes to a new generator "<name> must-run" that runs at
    exactly the floor. The rest becomes committable. Availability (p_max_pu as set before) is read as the share
    of units on the market, so it lowers p_nom of the committable part instead of each unit's output; otherwise
    gas (availability 0.49) could never run above its minimum load (0.45).
    """
    uc = pd.read_csv(UC_TABLE, index_col=0)
    g = n.generators
    gens = _german(n, UC_CARRIERS)
    gens = gens[(g.loc[gens, "p_nom"] > 0).values]
    if gens.empty:
        return
    pmax = n.get_switchable_as_dense("Generator", "p_max_pu")[gens]
    pmin = n.get_switchable_as_dense("Generator", "p_min_pu")[gens]
    mc = n.get_switchable_as_dense("Generator", "marginal_cost")[gens]
    p_nom = g.loc[gens, "p_nom"]

    floor_mw = pmin * p_nom                      # must-run output, MW
    free_mw = ((pmax - pmin) * p_nom).clip(lower=0)  # what the committable part may deliver, MW
    mr = gens[(floor_mw.max() > 1).values]
    uc_nom = free_mw.max()
    on = gens[(uc_nom > 1).values]

    # must-run part, output fixed at the floor
    if len(mr):
        mr_nom = floor_mw[mr].max()
        new = mr + " must-run"
        static = g.loc[mr].drop(columns=["p_nom", "p_min_pu", "p_max_pu", "marginal_cost"]).copy()
        static.index = new
        n.add("Generator", new, p_nom=mr_nom.values, **{c: static[c].values for c in
                                                        ["bus", "carrier", "efficiency"] if c in static})
        fixed = (floor_mw[mr] / mr_nom).set_axis(new, axis=1)
        n.generators_t.p_min_pu = pd.concat([n.generators_t.p_min_pu, fixed], axis=1)
        n.generators_t.p_max_pu = pd.concat([n.generators_t.p_max_pu, fixed], axis=1)
        n.generators_t.marginal_cost = pd.concat([n.generators_t.marginal_cost, mc[mr].set_axis(new, axis=1)],
                                                 axis=1)

    # committable rest
    for attr in ("p_min_pu", "p_max_pu"):
        df = getattr(n.generators_t, attr)
        setattr(n.generators_t, attr, df.drop(columns=gens, errors="ignore"))
    n.generators_t.p_max_pu = pd.concat([n.generators_t.p_max_pu, free_mw[on] / uc_nom[on]], axis=1)
    off = gens.difference(on)  # nothing left above the floor: no committable part
    n.generators.loc[off, "p_max_pu"] = 0.0
    carrier = g.loc[on, "carrier"]
    n.generators.loc[on, "p_nom"] = uc_nom[on]
    n.generators.loc[on, "committable"] = True
    for attr in UC_ATTRS:
        val = carrier.map(uc.loc[attr]).astype(float)
        n.generators.loc[on, attr] = val * uc_nom[on] if attr == "start_up_cost" else val
    print(f"Unit commitment: {len(on)} German units committable ({uc_nom[on].sum() / 1e3:.1f} GW), "
          f"{len(mr)} must-run parts ({floor_mw[mr].max().sum() / 1e3:.1f} GW peak)", flush=True)

# Step 4.5a: the grid run keeps every zone's market net position (redispatch from the day-ahead schedule).
# German TSOs redispatch after the auction; the scheduled exchange of every bidding zone is fixed by then, so
# congestion is relieved inside each zone. Prototype and results: workshop/notes/grid/ (wp45.py, README.md).
# The grid variant solves the market version of the same network first (same calibration up to here, DE+LU
# merged as in solve_week.py, same constraint hook and unit-commitment setting); the hook
# add_market_positions() in data/custom_extra_functionality.py pins every zone's net export to it (soft).
MARKET_ZONE_MERGE = {"LU": "DE"}  # DE and LU are one bidding zone


def _zone_net_positions(n: pypsa.Network) -> pd.DataFrame:
    """Net export of every zone (country; DE and LU as one zone "DE"), MW, from a solved network."""
    z = n.buses.country.replace(MARKET_ZONE_MERGE)
    out = {}
    for comp in ("Line", "Link"):
        df = n.static(comp)
        z0, z1 = df.bus0.map(z), df.bus1.map(z)
        cross = df.index[z0 != z1]
        flows = n.dynamic(comp)["p0"].reindex(columns=cross).fillna(0)
        for zone in sorted(set(z0[cross]) | set(z1[cross])):
            o, i = cross[z0[cross] == zone], cross[z1[cross] == zone]
            out[zone] = out.get(zone, 0) + flows[o].sum(axis=1) - flows[i].sum(axis=1)
    return pd.DataFrame(out)


def _linearized_uc(config: dict) -> bool:
    """Same unit-commitment setting as the real solve (step 6c flag, wherever it is set; default off)."""
    for section in (config.get("solving", {}).get("options", {}), config.get("backcast", {})):
        if "linearized_unit_commitment" in section:
            return bool(section["linearized_unit_commitment"])
    return False


def keep_market_positions(n: pypsa.Network, variant: str, config: dict) -> None:
    """Grid variant only: solve the market version of this network and remember every zone's net position.

    Must be called after every other change in calibrate(), so the pre-solve is the real market run.
    """
    if variant != "grid":
        return
    import importlib.util

    from scripts.backcast.solve_week import drop_unused, merge_price_zone

    m = n.copy()
    drop_unused(m)
    merge_price_zone(m, config["backcast"]["price_zone"])
    hook = None
    hook_path = config["solving"]["options"].get("custom_extra_functionality")
    if hook_path:
        spec = importlib.util.spec_from_file_location(Path(hook_path).stem, hook_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        hook = mod.custom_extra_functionality
    solving = config["solving"]
    kwargs = {"linearized_unit_commitment": True} if _linearized_uc(config) else {}
    status, cond = m.optimize(
        solver_name=solving["solver"]["name"],
        solver_options=solving["solver_options"][solving["solver"]["options"]],
        transmission_losses=solving["options"]["transmission_losses"],
        extra_functionality=(lambda mm, sns: hook(mm, sns, None)) if hook else None,
        **kwargs,
    )
    if status != "ok":
        raise RuntimeError(f"market pre-solve for keep_market_positions failed: {status}, {cond}")
    # plain attribute, read by the hook, not written to the .nc
    n._market_zones = _zone_net_positions(m)
    n._market_dispatch = m.generators_t.p.copy()  # read by cap_res_at_market_schedule() (test A, u06)
    print(f"keep_market_positions: market pre-solve done (UC {bool(kwargs)}), DE net export mean "
          f"{n._market_zones['DE'].mean():.0f} MW", flush=True)


# Test A (u06, not yet agreed with u05): redispatch can only lower German wind and solar below what they sold in
# the day-ahead market, never raise it. With 7a the market run curtails at negative prices; in the grid run the
# calculatory price of 4.5b made all German RES nearly must-take, so the grid run took back part of the market's
# own curtailment. Cap each German RES generator in the grid run at its market pre-solve dispatch.
def cap_res_at_market_schedule(n: pypsa.Network, variant: str) -> None:
    """Grid variant only: German RES output <= its dispatch in the market pre-solve (keep_market_positions).

    Applied as a variable bound in data/custom_extra_functionality.py (add_res_market_cap); p_max_pu stays the
    weather availability, so compute_metrics.py still counts the market's own curtailment in the grid run.
    """
    if variant != "grid" or not hasattr(n, "_market_dispatch"):
        return
    gens = _german(n, RES_CARRIERS).intersection(n._market_dispatch.columns)
    n._res_cap = n._market_dispatch[gens].clip(lower=0)
    print(f"cap_res_at_market_schedule: {len(gens)} German RES capped at their market schedule", flush=True)


# Step 4.5b: German wind and solar carry the TSOs' calculatory price in the grid run (Redispatch 2.0).
# The four TSOs publish one uniform price at which renewables enter the redispatch ranking, derived from
# the BNetzA minimum factor (10 for renewables, decision of 30.11.2020, § 13j EnWG) and the average cost of
# conventional redispatch. Period 01.10.2024-30.09.2025: 325.8 EUR/MWh (netztransparenz.de, Redispatch ->
# Kalkulatorische Preise). Covers all weeks of the backcast up to 30 Sep 2025. Not fitted to the training weeks.
RES_CALCULATORY_PRICE = 325.8  # EUR/MWh
RES_CARRIERS = ["onwind", "offwind-ac", "offwind-dc", "offwind-float", "solar", "solar-hsat", "solar rooftop"]


def redispatch_res_cost(n: pypsa.Network, variant: str) -> None:
    """Grid variant only: curtailing German wind and solar costs the calculatory price (marginal cost minus it)."""
    if variant != "grid":
        return
    gens = _german(n, RES_CARRIERS)
    n.generators.loc[gens, "marginal_cost"] -= RES_CALCULATORY_PRICE
    tv = n.generators_t.marginal_cost.columns.intersection(gens)
    if len(tv):
        n.generators_t.marginal_cost[tv] -= RES_CALCULATORY_PRICE
    print(f"redispatch_res_cost: {len(gens)} German RES generators at -{RES_CALCULATORY_PRICE} EUR/MWh "
          f"in the grid run", flush=True)

# ---------------------------------------------------------------------------------------------------
# Step 7a: bidding of German wind and solar under the EEG. Derivation and sources: workshop/notes/price/negbids.md
# ---------------------------------------------------------------------------------------------------

# As built, all German wind and solar bid about 0 and are fully curtailable, so the price never goes below 0.
# Real bids depend on how a plant is paid (fixed before any run, from rules and 2024/2025 statistics, never
# from the training weeks):
# - fixed feed-in tariff (small PV < 100 kW): sold by the TSOs, price-independent (-500, the SDAC floor); since
#   25 Feb 2025 the TSOs offer the remote-controllable part at random limits of -200..-100 (§ 5 EEV): -150.
# - market premium (Marktpraemie): bid = -(1 - s) x max(0, AW - MW). AW = typical anzulegender Wert of the
#   cohort, MW = monthly market value of the previous month (published before the auction). s = share of
#   negative hours that lie in runs long enough to cancel the premium under § 51 EEG (3/4/6-hour rule by
#   commissioning year; plants before 2016 have no such rule, s = 0; plants since 25 Feb 2025 lose it in every
#   negative quarter-hour, s = 1). s from the 2024 DE-LU day-ahead prices (457 negative hours).
# - other direct marketing (PPA, post-EEG) and the rest: about 0 (unchanged).
# Same bids in both variants: redispatch compensates lost revenue incl. premium (§ 13a EnWG), and small PV
# under the fixed tariff is distribution-connected and outside the TSOs' redispatch.
NEG_RUN_SHARE_2024 = {"none": 0.0, "6h": 0.613, "4h": 0.851, "3h": 0.930, "qh": 1.0}
# (tranche, share of the technology's German capacity, AW in ct/kWh or the fixed-tariff kind, § 51 rule)
EEG_TRANCHES = {
    "solar": [
        ("fixed", 0.48, "fixed", None),            # fixed tariff, not remote-controllable
        ("fixed-ctrl", 0.16, "fixed-ctrl", None),  # fixed tariff, remote-controllable (>= 25 kW)
        ("mp-pre2016", 0.056, 12.0, "none"),
        ("mp-2016", 0.056, 6.5, "6h"),
        ("mp-2021", 0.046, 6.0, "4h"),
        ("mp-2023", 0.097, 6.0, "3h"),
        # rest 0.105: market premium since 25 Feb 2025 (s = 1) and other direct marketing: unchanged
    ],
    "onwind": [
        ("mp-pre2016", 0.32, 8.9, "none"),
        ("mp-2016", 0.22, 7.8, "6h"),
        ("mp-2021", 0.066, 6.3, "4h"),
        ("mp-2023", 0.115, 7.5, "3h"),
        # rest 0.279: post-EEG / PPA (other direct marketing) and new plants: unchanged
    ],
    "offwind": [
        ("mp-pre2016", 0.30, 15.4, "none"),
        ("mp-2016", 0.39, 15.4, "6h"),
        # rest 0.31: zero-subsidy farms (2021+) and other direct marketing: unchanged
    ],
}
EEG_CARRIERS = {"solar": ["solar", "solar-hsat"], "onwind": ["onwind"],
                "offwind": ["offwind-ac", "offwind-dc", "offwind-float"]}
FIXED_TARIFF_BID = {"fixed": -500.0, "fixed-ctrl": -150.0}
EEV_LIMIT_START = pd.Timestamp("2025-02-25")  # Solarspitzengesetz: before, all fixed-tariff volume at -500
# Monthly market values (Monatsmarktwerte, netztransparenz.de), ct/kWh: (solar, onwind, offwind). Only months up
# to August 2025; the month of the test week is never used (a week bids with the previous month's value).
MARKET_VALUE = {
    "2024-12": (11.171, 7.237, 8.077),
    "2025-01": (11.511, 8.506, 9.702),
    "2025-02": (11.099, 11.591, 11.741),
    "2025-05": (1.997, 6.171, 6.338),
    "2025-07": (5.923, 8.171, 8.294),
    "2025-08": (3.832, 6.824, 6.689),
}
MARKET_VALUE_2024 = (4.624, 6.293, 6.777)  # annual 2024, fallback for months not in the table


def _eeg_bids(snapshots: pd.DatetimeIndex) -> pd.DataFrame:
    """Bid in EUR/MWh per snapshot and (technology, tranche)."""
    prev = (snapshots.to_period("M") - 1).astype(str)
    missing = sorted(set(prev) - set(MARKET_VALUE))
    if missing:
        print(f"WARNING eeg_bidding: no market value for {missing}, using the 2024 annual value", flush=True)
    cols = {}
    for k, tech in enumerate(EEG_TRANCHES):
        mw = pd.Series([MARKET_VALUE.get(p, MARKET_VALUE_2024)[k] for p in prev], index=snapshots)
        for name, _, aw, rule in EEG_TRANCHES[tech]:
            if aw in FIXED_TARIFF_BID:
                bid = pd.Series(FIXED_TARIFF_BID[aw], index=snapshots)
                bid[snapshots < EEV_LIMIT_START] = FIXED_TARIFF_BID["fixed"]
            else:
                bid = -(1 - NEG_RUN_SHARE_2024[rule]) * (aw - mw).clip(lower=0) * 10.0
            cols[(tech, name)] = bid
    return pd.DataFrame(cols)


def eeg_bidding(n: pypsa.Network) -> None:
    """Split each German wind and solar generator into EEG bid tranches (same carrier, same profile)."""
    bids = _eeg_bids(n.snapshots)
    g = n.generators
    copy_attrs = ["bus", "carrier", "efficiency", "build_year", "lifetime"]
    report = {}
    for tech, tranches in EEG_TRANCHES.items():
        gens = _german(n, EEG_CARRIERS[tech])
        gens = gens[(g.loc[gens, "p_nom"] > 0).values]
        if gens.empty:
            continue
        base = n.generators.loc[gens].copy()
        pmax_all = n.get_switchable_as_dense("Generator", "p_max_pu")[gens]
        rest = 1.0 - sum(t[1] for t in tranches)
        for name, share, _, _ in tranches:
            new = pd.Index([f"{gen} eeg-{name}" for gen in gens])
            bid = bids[(tech, name)]
            static = bid.nunique() == 1
            mc = base.marginal_cost.values + (bid.iloc[0] if static else 0.0)
            kwargs = {a: base[a].values for a in copy_attrs if a in base}
            n.add("Generator", new, p_nom=base.p_nom.values * share, marginal_cost=mc,
                  p_max_pu=pmax_all.set_axis(new, axis=1), **kwargs)
            if not static:
                mc_t = pd.DataFrame({nm: bid + m for nm, m in zip(new, base.marginal_cost.values)},
                                    index=n.snapshots)
                n.generators_t.marginal_cost = pd.concat([n.generators_t.marginal_cost, mc_t], axis=1)
            report[f"{tech} {name}"] = (round(bid.min(), 1), round(bid.max(), 1))
        n.generators.loc[gens, "p_nom"] = base.p_nom * rest
        for attr in ("p_nom_min", "p_nom_max"):
            fin = np.isfinite(base[attr])
            n.generators.loc[gens[fin.values], attr] = base.loc[fin, attr] * rest
    print(f"EEG bids, EUR/MWh (min, max): {report}", flush=True)


def calibrate(n: pypsa.Network, variant: str, config: dict) -> None:
    """
    Adjust the network before it is solved.

    Parameters
    ----------
    n : pypsa.Network
        One week of 2025 plus lead-in days, hourly, fleet and grid fixed.
    variant : str
        "grid" (all line limits) or "market" (Germany and Luxembourg will be
        merged into one price zone right after this function returns).
    config : dict
        The full workflow configuration.
    """
    # WP1 wind
    relocate_offshore(n)
    wind_availability(n)
    # solar_availability(n)  # step 6h, tested, not adopted (scores.md); if used: before eeg_bidding (7a copies p_max_pu)

    # WP2 fuel and CO2 prices
    fuel_prices(n, config)

    # WP3 Nordic hydro water value (no effect without NO/SE in the model)
    nordic_water_value(n, config)
    alpine_water_value(n, config)
    # reservoir_release_budget(n)  # step 5d, tested, not adopted (scores.md)

    # WP3 price shape
    thermal_availability(n)
    lignite_fuel_cost(n)
    core_net_position_limits(n)

    # WP-X neighbours
    neighbour_nuclear(n)
    border_trade_limits(n)

    # Step 6: German thermal must-run
    waste_must_run(n)
    chp_gas_floor(n)
    # unit_commitment(n)  # step 6c, tested, not adopted (scores.md); if used: last, it reads the floors above

    # Step 7a: EEG bidding of German wind and solar (negative bids; fixed-tariff PV as must-take)
    eeg_bidding(n)

    # Step 4.5: redispatch from the market schedule (grid variant only). Keep these two LAST:
    # the market pre-solve must see the final network, and the RES cost must not enter it.
    keep_market_positions(n, variant, config)
    # cap_res_at_market_schedule(n, variant)  # test A (u06), tested, not adopted (scores.md, EXCHANGE.md)
    redispatch_res_cost(n, variant)
