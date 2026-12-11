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
- WP3 Nordic hydro water value (only with config/config.nordic.yaml, where NO and SE are modelled).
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
    pm[on] = ymax * (1 - np.exp(-np.power(pm[on].clip(lower=0) / c, p)))
    off = _german(n, ["offwind-ac", "offwind-dc", "offwind-float"]).intersection(pm.columns)
    a, ymax = OFFWIND_CURVE
    pm[off] = ymax * np.tanh(a * pm[off].clip(lower=0) / ymax)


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
    su = n.storage_units
    country = su.bus.map(n.buses.country)
    hydro = su.index[(su.carrier == "hydro") & country.isin(list(WATER_VALUE_ZONE))]
    if hydro.empty:
        return

    tz = config["backcast"]["timezone"]
    first_day = n.snapshots[0].tz_localize("UTC").tz_convert(tz).normalize().tz_localize(None)
    window = pd.date_range(end=first_day - pd.Timedelta(days=1), periods=WATER_VALUE_WINDOW_DAYS, freq="D")
    prices = pd.read_csv(NORDIC_PRICES, index_col=0, parse_dates=True)
    missing = window.difference(prices.index)
    if len(missing):
        raise ValueError(
            f"{NORDIC_PRICES.name} lacks {len(missing)} days of the water-value window "
            f"{window[0].date()}..{window[-1].date()}; extend it (never with days of the test week)."
        )
    value = prices.loc[window].mean()

    su.loc[hydro, "cyclic_state_of_charge"] = False
    su.loc[hydro, "state_of_charge_initial"] = RESERVOIR_START_FILL * su.loc[hydro, "max_hours"] * su.loc[hydro, "p_nom"]
    su.loc[hydro, "marginal_cost"] = country[hydro].map(WATER_VALUE_ZONE).map(value)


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

    # WP2 fuel and CO2 prices
    fuel_prices(n, config)

    # WP3 Nordic hydro water value (no effect without NO/SE in the model)
    nordic_water_value(n, config)
