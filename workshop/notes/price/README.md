# WP3 price shape: diagnostics and derivations

## Scripts
- `diag_price.py <monday>`: marginal costs and efficiencies by carrier in DE, price-setting carrier, net export per neighbour, neighbour prices (market run).
- `fetch_actual.py`: actual German generation by type for the two **training** weeks (Energy-Charts). Diagnostic only, not a fit target.
- `compare_dispatch.py <monday>`: model (market run) vs actual generation by carrier, mean/min/max over the scored week.
- `fetch_2024.py`, `stats_2024.py`: hourly German output of **2024** (the year before the backcast) → thermal availability and monthly must-run floors used in `calibrate()`.
- `fetch_jao_maxnetpos.py`: JAO Core `maxNetPos` (the ex-ante flow-based domain, published before the auction) → `data/backcast/jao/`.

Sign of Energy-Charts "Cross border electricity trading": **positive = import** (checked on 12 Dec 2024, a 13.5 GW import in the Dunkelflaute, and on the windy 6 Jan 2025, an 8 GW export). The balance "generation − load" is biased by about 3–4 GW and is not used.

## Diagnosis on the reference model (WP1+WP2), January week, GW mean (min / max)

| | model | actual |
|---|---|---|
| lignite | 8.4 (0 / 10.2) | 8.4 (3.1 / 12.6) |
| hard coal | 9.8 (0 / 14.5) | 4.8 (1.4 / 7.3) |
| gas | 1.1 (0 / 4.6) | 8.0 (3.2 / 12.9) |
| biomass | 9.0 flat | 4.4 (3.7 / 5.1) |
| net export | 9.3 | 2.3 |

- Biomass ran at nameplate (9 GW at 20 EUR/MWh); EEG plants with flexibility overbuild really run at about 47 % all year.
- In a cold, tight week, hard coal never exceeded 7.3 of 15.3 GW: grid reserve, outages.
- Gas has a floor (heat-led CHP, industry) that the model lacks.
- Lignite (114 EUR/MWh) was costlier than hard coal (108): the cost data's 7.9 EUR/MWh_th is a full mining cost.
- The model exported up to 20 GW (January) and 37 GW (June) over AC lines of about 50 GW. In 2024 the real net exchange stayed between about −12.5 and +13 GW (1st/99th percentile).
- Not WP3, but relevant for prices: model solar is far above measured (June mean 20 vs 13 GW, peak 68 vs 40 GW; January 4.5 vs 1.7 GW), and run-of-river is too high in January (3.8 vs 2.0 GW). A solar availability check like WP1 is worth doing.

## Changes (each step on top of the previous one)
- **3a** `thermal_availability()`: German lignite, coal, gas, oil and biomass are capped at the 2024 market availability: the most delivered in the 50 hours of highest residual load of 2024, over installed capacity. Lignite 0.95, coal 0.59, gas 0.49, oil 0.29, biomass 0.58. On top come monthly must-run floors, the 5th percentile of 2024 output per month; gas floors go on CCGT only. Cross-check: the January gas floor from 2024 (3.2 GW) equals the real minimum of the January 2025 training week.
- **3b** `lignite_fuel_cost()`: lignite fuel at the short-run mining cost, 3.1 EUR/MWh_th (DIW Data Documentation 92; the literature range is 1.4–6), instead of 7.9, in every country.
- **3c** `core_net_position_limits()` together with `add_core_net_position_limit()` in `data/custom_extra_functionality.py`: in each hour, the DE-LU net export over AC lines to the Core neighbours (AT, BE, CZ, FR, NL, PL) stays within JAO's published [minNP, maxNP]. Applied in both variants. The DK and CH borders and ALEGrO stay line-limited.

Scores: see `workshop/notes/scores.md`.
