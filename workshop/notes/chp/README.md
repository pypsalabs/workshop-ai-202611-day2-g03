# Step 6b: gas CHP floor by temperature

## Data (no test-week outcomes)
- `fetch_temperature_2024.py`: hourly 2 m temperature of 2024, Open-Meteo archive (ERA5), 14 large German cities
  weighted by population -> `temperature_de_2024.csv`.
- `temperature_2025_from_cutout.py`: the same 14 points from the model's own weather (cutout
  europe-2025-sarah3-era5) -> `data/backcast/temperature_de_2025.csv` (daily, read by `calibrate()`).
  Check: January 2025 cutout vs Open-Meteo, daily MAE 0.22 degC (cutout 0.2 degC colder), so 2024 and 2025 fit together.
- German gas output of 2024: `workshop/notes/price/actual_de_2024.csv` (Energy-Charts, u05's `fetch_2024.py`).

## Rule (set before the model run)
Daily minimum of 2024 gas output against HDD = max(0, 15 degC - daily mean temperature), 10th-percentile
quantile regression: floor = 1.164 + 0.193 x HDD GW (median would be 1.51 + 0.33 x HDD). The 10th percentile
mirrors the 5th percentile of step 3a: what ran even on the low days. Put on German CCGT only, as in 3a.

| daily mean temperature, degC | -8 | 0 | 4 | 8 | 12 | >= 16 |
|---|---|---|---|---|---|---|
| 2024 daily minimum of gas output, median GW | 8.7 | 6.0 | 4.7 | 3.5 | 2.0 | 1.4-1.7 |
| floor from the regression, GW | 5.5 | 4.1 | 3.3 | 2.5 | 1.7 | 1.2 |

## Result
Floor in the January week 2.5-4.2 GW (3a: flat 3.2 GW), June 1.2 GW (3a: 1.2 GW). Scores unchanged within noise
(`workshop/notes/scores.md`, step 6b). The floor is not what is missing: real gas ran at 8.0 GW on average in the
January week against 3.3 GW in the model, and most of that gap lies above the floor. Candidates (not tested):
a heat credit lowering the electricity bid of CHP units, or unit commitment (start-up costs, minimum load).
