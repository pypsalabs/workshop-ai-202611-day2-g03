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
"""

import numpy as np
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
    share = {b: mw / sum(OFFSHORE_CLUSTERS_DE.values()) for b, mw in OFFSHORE_CLUSTERS_DE.items()}
    missing = [b for b in share if built.get(b, 0) <= 0]
    if missing:
        raise ValueError(f"no offshore generator to scale at {missing}")
    for gen in off:
        bus = n.generators.at[gen, "bus"]
        f = share.get(bus, 0.0) * total / built[bus] if built[bus] > 0 else 0.0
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
