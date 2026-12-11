# Scoring log

One row per change: what, why, scores of both training weeks.
Price MAE in EUR/MWh, curtailment as daily MAE in GWh/day (week total model / observed in GWh).

| step | change | reason | Jan price MAE (bias) | Jan curt. MAE (total) | Jun price MAE (bias) | Jun curt. MAE (total) |
|---|---|---|---|---|---|---|
| 0 | baseline, `calibrate()` empty | starting point | 22.2 (+3.0) | 20.4 (237 / 322) | 18.7 (−4.3) | 72.5 (736 / 230) |
| 1a | WP1 wind, offshore relocation only (`relocate_offshore()`) | real farm locations: 82 % North Sea instead of 22 % | 22.2 (+3.2) | 17.1 (289 / 322) | 18.7 (−4.5) | 81.3 (799 / 230) |
| 1 | WP1 wind: offshore to real farm clusters, availability curves (commit 6e61da6) | real farm locations; curves fitted on measured 2025 without September | 25.6 (+7.4) | 40.8 (36 / 322) | 19.4 (−1.5) | 42.0 (520 / 230) |
| 2 | WP2 fuel and CO2: monthly 2025 prices (TTF, coal, Brent from World Bank; EUA auctions; ECB USD/EUR), all countries | fuel and CO2 prices known before the auction; defaults were flat (gas 42.9, coal 7.8 EUR/MWh_th, CO2 74) | 29.0 (+19.1) | 38.9 (50 / 322) | 18.7 (+0.1) | 42.3 (521 / 230) |
| 3n | Nordic variant: NO and SE modelled (config/config.nordic.yaml), reservoirs at a water value (`nordic_water_value()`) | Germany's Nordic links (NordLink, Baltic Cable, via DK/NL/PL) were missing; weekly cyclic reservoirs shed load in NO in January (118 GWh) and dumped hydro at 0 EUR/MWh in June, so water value = mean NO2/SE4 price of the 28 days before the week | 27.6 (+16.8) | 45.8 (1 / 322) | 23.1 (−5.1) | 28.7 (318 / 230) |

Notes on step 1: price correlation Jan 0.83 → 0.91, Jun unchanged 0.90. January grid
curtailment almost vanishes; June curtailment still solar-driven (WP4).

Step 1a isolates the relocation (workshop/notes/steps/A-offshore-moved): price unchanged, curtailment
up in both weeks because offshore power now lands in the North Sea, behind the north-south bottleneck.
So the drop of January curtailment in step 1 comes from the availability curves (less wind), not from
the relocation. Side by side: workshop/notes/steps/compare.png.

Notes on step 2: gas Jan 48.3, Jun 36.6 EUR/MWh_th; coal 14.3 / 11.7 (was 7.8). June price
bias goes to zero; January price rises by 19 EUR/MWh on average above observed (correlation
0.91 -> 0.88). So in January, either too few cheap resources set the price (imports, lignite and
coal availability, wind after WP1) or the thermal efficiencies are too low. Not tuned away.

Notes on step 3n (adopted as the reference model on 2026-12-11): no load shedding left anywhere (the
reference still sheds 605 MWh in Germany in January). Without the water value the variant scored
Jan 30.4 (+21.2) / 45.9 and Jun 34.8 (−24.0) / 72.0. With it: January price closer, June price now
5 EUR/MWh too low, June curtailment better, January curtailment gone. Water values: Jan NO2 61.0,
SE4 56.9; Jun 56.2 / 46.1 EUR/MWh. Plot: workshop/notes/status_nordic.png.
