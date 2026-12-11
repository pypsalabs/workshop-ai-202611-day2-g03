# Scoring log

One row per change: what, why, scores of both training weeks.
Price MAE in EUR/MWh, curtailment as daily MAE in GWh/day (week total model / observed in GWh).

| step | change | reason | Jan price MAE (bias) | Jan curt. MAE (total) | Jun price MAE (bias) | Jun curt. MAE (total) |
|---|---|---|---|---|---|---|
| 0 | baseline, `calibrate()` empty | starting point | 22.2 (+3.0) | 20.4 (237 / 322) | 18.7 (−4.3) | 72.5 (736 / 230) |
| 1 | WP1 wind: offshore to real farm clusters, availability curves (commit 6e61da6) | real farm locations; curves fitted on measured 2025 without September | 25.6 (+7.4) | 40.8 (36 / 322) | 19.4 (−1.5) | 42.0 (520 / 230) |

Notes on step 1: price correlation Jan 0.83 → 0.91, Jun unchanged 0.90. January grid
curtailment almost vanishes; June curtailment still solar-driven (WP4).
