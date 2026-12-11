# Neighbour plants (WP-X)

`nuclear_2024.csv`: hourly nuclear output of FR, BE, CH, CZ, NL in 2024, MW, UTC (Energy-Charts
`/public_power`, Fraunhofer ISE, CC BY 4.0). Fetched by the `exchange` agent with `fetch_2024.py`
(the year before; no 2025 outcomes).

Used by `neighbour_nuclear()` in `workshop/calibration.py`: per month, availability = 99th percentile of
the 2024 output, must-run = 5th percentile, spread pro rata over the model's nuclear `p_nom` of each country
(the tables `NUCLEAR_MAX_GW` and `NUCLEAR_MIN_GW` are computed from this file).

Why: as built, FR nuclear is available at 47 GW in every month and may fall to 0. In June that is 6 GW more
than ever ran in June 2024, and the model backs it off to 10 GW at noon to absorb German solar, then exports
it to Germany in the evening at about 35 EUR/MWh (`workshop/notes/price/exports.md`, cause 1).

Not covered: SE nuclear (no 2024 series here), BE closures during 2025 (Doel 1/2, Tihange 1; the model's
BE p_nom of 3.0 GW caps the 2024 values anyway).
