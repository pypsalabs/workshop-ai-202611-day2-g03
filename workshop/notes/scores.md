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
| 3a | WP3 (on top of step 2, without NO/SE) German thermal availability and monthly must-run floors from 2024 output (`thermal_availability()`) | biomass ran at nameplate, hard coal fully available, no gas CHP floor; 2024 scarcity-hour output and monthly 5th percentile | 28.8 (+20.0) | 35.6 (73 / 322) | 17.6 (−1.4) | 56.8 (708 − 85 market) |
| 3b | + lignite fuel at short-run mining cost 3.1 instead of 7.9 EUR/MWh_th, all countries (`lignite_fuel_cost()`) | 7.9 is a full mining cost; dispatch sees only the variable cost (DIW DD 92) | 26.5 (+16.2) | 35.4 (74 / 322) | 18.1 (−2.1) | 56.6 |
| 3c | + DE-LU net position to Core within JAO maxNetPos, hourly, both variants (`core_net_position_limits()`, `add_core_net_position_limit()`) | trade is limited by the flow-based domain published before the auction, not by the 50 GW of AC lines | 26.4 (+16.1) | 35.5 (73 / 322) | 16.8 (−3.4) | 52.5 (754 − 160 market) |
| 4n | Nordic reference (3n) + WP3 3a-3c, merged (run de-backcast-2025-nordic) | one shared model: u05's WP3 on top of the Nordic variant | 24.3 (+12.4) | 45.4 (4 / 322) | 26.8 (−15.0) | 28.3 (514 − 92 market = 422 / 230) |
| 5a | 4n + Alpine and French reservoirs at a water value (`alpine_water_value()`), same rule as NO/SE | AT/CH/FR reservoirs (24 GW, 600-800 h) were cyclic at 0 EUR/MWh and released the week's inflow as free evening power; water value = mean zone price of the 28 days before (AT/CH/FR, data up to 12 Sep 2025) | 24.2 (+13.3) | 45.3 (5 / 322) | 25.4 (−12.9) | 29.8 (430 / 230) |
| 5b | 5a + neighbour nuclear: monthly availability (2024 P99 output) and must-run (2024 P5) for FR, BE, CH, CZ (`neighbour_nuclear()`) | as built FR nuclear was 47 GW all year and could fall to 0: in June 6 GW above any June-2024 hour, backing off at noon to absorb German solar; same rule as the German thermal fleet (3a) | 22.5 (+10.6) | 45.3 (5 / 322) | 24.9 (−14.5) | 18.3 (345 / 230) |
| 5c | 5b + trade limits on the non-Core borders DK and CH, both variants (`border_trade_limits()`, `add_border_limits()`) | the model's DE-DK (5.6 GW) and DE-CH (14 GW) lines are physical ratings; the market may trade only the offered capacity, 2024 P99 of the scheduled exchange: DK ±3.4, CH export 1.4 / import 4.0 GW | 23.0 (+11.3) | 45.3 (5 / 322) | 20.6 (−13.0) | 20.0 (153 / 230) |
| 5d | *tested, not adopted:* 5c + weekly release budget of the water-valued reservoirs (`reservoir_release_budget()`, call commented out) | release at most annual inflow x the window's share of annual demand; a flat water value with a half-full store is an unlimited supply at that price | 27.0 (+16.6) | 45.6 (3 / 322) | 16.6 (−4.2) | 19.9 (146 / 230) |
| 5e | *tested, not adopted:* 5c + per-border limits also on the Core borders AT, CZ, PL, FR, NL (2024 P99 scheduled exchange), on top of the JAO net position | on the storm days Germany passes Nordic/Danish imports on to AT/CZ/PL (physical 6.7 / 4.5 / 4.8 GW); the net-position limit does not see transit | 19.4 (+6.5) | 45.2 (5 / 322) | 22.5 (−17.0) | 24.9 (158 / 230) |
| 5f-a | *WP1 re-test:* 5c without both wind curves (relocation kept) | agreed re-test (PLAN.md WP1) | 14.3 (+0.2) | 19.8 (224 / 322) | 20.8 (−14.7) | 22.4 (250 / 230) |
| 5f-b | *WP1 re-test:* 5c, onshore curve kept, offshore curve off | | 21.7 (+9.6) | 33.9 (85 / 322) | 21.5 (−15.1) | 23.6 (236 / 230) |
| 5f | **5c without the onshore curve** (offshore curve and relocation kept) | onshore curve worse in both weeks (agreed rule); fitted on measured output, which lacks DSO curtailment and negative-price reductions in strong wind, so it removed the peaks the model must curtail | 17.1 (+4.5) | 33.9 (85 / 322) | 19.6 (−12.5) | 18.7 (154 / 230) |
| 6a | 5f + German waste incineration as must-run (`waste_must_run()`): cap 1.16 GW, monthly floor 0.52-1.03 GW from 2024 | waste plants burn what is delivered regardless of price (2024 flat at 1.04 GW); as built 3.1 GW at 114 EUR/MWh, June 0.1 GW; same rule as 3a | 16.8 (+4.3) | 33.3 (89 / 322) | 20.0 (−13.4) | 18.9 (158 / 230) |
| 6b | 6a + German gas CHP floor by daily temperature instead of a flat monthly P5 (`chp_gas_floor()`): 1.16 + 0.193 x HDD GW | heat-led CHP follows heat demand; 2024 daily minimum of gas output vs HDD, 10th-percentile quantile regression, temperature from the model's weather (workshop/notes/chp/) | 17.1 (+4.3) | 33.7 (86 / 322) | 20.0 (−13.3) | 18.9 (159 / 230) |
| 6c | *tested, not adopted:* 6b + linearised unit commitment of German lignite, coal, CCGT (`unit_commitment()`, call commented out): must-run part fixed at the floor, rest committable with data/unit_commitment.csv (min load, min up/down, start-up cost; no ramps) | without start-up costs night prices cannot fall below the cost of the marginal thermal unit | 16.8 (+4.1) | 33.3 (89 / 322) | 19.9 (−13.3) | 19.2 (145 / 230) |
| 7a | 6b + EEG bidding of German wind/solar (`eeg_bidding()`): fixed-tariff PV -500/-150, market-premium cohorts -(1-s)(AW-MW_prev), rest 0 | real bidding under EEG/EEV, shares and rules from 2024/25 statistics (workshop/notes/price/negbids.md) | 17.1 (+4.3) | 34.4 (81 / 322) | 19.9 (−13.4), 11/32 neg h | 24.0 (80 / 230) |
| 4.5a/b | 6b + grid run keeps every zone's market net position (`keep_market_positions()`, soft, market pre-solved in `calibrate()`) + German RES curtailment at the TSO calculatory price 325.8 EUR/MWh in the grid run only (`redispatch_res_cost()`) | redispatch starts from the market schedule and cannot re-trade across borders; TSOs curtail RES last and pay a published calculatory price (netztransparenz 10/2024-09/2025), rule fixed before the run | 17.1 (+4.3) | 5.3 (347 / 322) | 20.0 (−13.3) | 16.3 (331 / 230) |
| **6b+4.5+7a** | **4.5a/4.5b and 7a together (state on main, 3daa43a)** | both rules as above; no parameter changed for the combination | **17.1 (+4.3)** | **5.3 (348 / 322)** | **19.9 (−13.4), 11/32 neg h** | **15.9 (321 / 230)** |
| 6d | 6b + fix of the 3a capacity denominator: each 2024 hour over the capacity installed at that time (end-2023 before the closures of 31 Mar 2024, end-2024 after) instead of the mean of both | the January 2024 peak (18.4 GW still installed) gave lignite 0.946, more than ran in any hour after the closures; now lignite 0.901, coal 0.547, oil 0.318; monthly floors re-derived the same way | 17.3 (+5.0) | 33.9 (84 / 322) | 20.1 (−13.6) | 18.5 (155 / 230) |
| **merged (main)** | **6b + 4.5a/4.5b + 7a + 6d**, all on main (u05 + u06) | each rule as above; no parameter changed for the combination | **17.3 (+5.0)** | **5.3 (352 / 322)** | **20.0 (−13.7), 11/32 neg h** | **16.1 (317 / 230)** |
| A | *tested, not adopted:* merged + German RES in the grid run capped at their market pre-solve dispatch (`cap_res_at_market_schedule()` + `add_res_market_cap()`, call commented out) | redispatch can only lower RES below the market schedule; with 4.5b (−325.8 EUR/MWh in the grid run) the grid run took back market curtailment at negative prices | 17.3 (+5.0) | 5.3 (352 / 322) | 20.0 (−13.7) | 25.4 (408 / 230) |
| 6h | *tested, not adopted:* merged + German solar p_max_pu x monthly factor 0.40-0.68 (`solar_availability()`, call commented out) | model solar 1.5-2.5x measured in every month of 2025 (peaks 87 vs 50 GW); factor = measured/model over positive-price hours, 2025 without September and the training weeks, September = mean(Aug, Oct) | 18.5 (+7.6) | 7.0 (314 / 322) | 21.1 (−3.9), 0/32 neg h | 23.0 (391 / 230) |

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

Notes on steps 3a-3c (scored on top of step 2, without NO/SE; details in workshop/notes/price/README.md): January dispatch by carrier now matches the real
week within about 1 GW (lignite, coal, biomass, oil, and the minimum levels); gas is still low (4.0 vs 8.0 GW).
The January price is still 16 EUR/MWh too high and flat; no negative hours in June (32 observed). In June, 3a
raises grid curtailment, because must-run plants behind bottlenecks cannot be redispatched (a WP4 question).
The Core limit binds in 28 of 216 hours in January. Unscored sanity week 2025-03-10: price 26-106 EUR/MWh,
70 MWh of load shedding.

Notes on step 4n (merge of 3n and 3a-3c): no load shedding. January price better than either part
(bias +16.8 / +16.1 -> +12.4), January curtailment still missing (4 / 322 GWh). June price 10 EUR/MWh lower
than 3n: evenings 62 model vs 89 observed EUR/MWh (midday 22 vs 12). In the June evening NO/SE export about
5 GW (max 7.6) at their water value (NO 56, SE 46 EUR/MWh) and set the German price, where gas did before;
with cheaper lignite and the must-run floors less gas is needed. The effects do not add up; open question
whether a flat water value (mean price of the 28 days before) is too low for peak hours. Adopted as the reference
model on 2026-12-11.

Notes on step 5a (2026-12-11, adopted): water values Jan AT 125.7, CH 122.6, FR 93.2; Jun 64.1 / 60.6 / 28.4
EUR/MWh. June price bias −15.0 -> −12.9, January neutral. The June evening is still set by storage and hydro
around 65-72 EUR/MWh (observed 120-134); FR stays at 35 EUR/MWh in the evening with spare nuclear (next step).
WP4.5a prototype (grid run keeps market positions) is documented in workshop/notes/grid/README.md, not adopted.

Notes on step 5b (2026-12-11, adopted): helps both weeks. January price correlation 0.91, June 0.92. June net
export still swings from +21 GW at 14:00 to −12 GW at 22:00 (measured about +9 / −4): neighbour pumped storage
(~37 GW between noon and evening in FR, AT, CH, PL, BE, LU, CZ) and reservoirs at a flat water value. Open: a
reservoir at a flat water value with a half-full 600 h store is an unlimited supply at that price, which caps
the evening price near 70 EUR/MWh (observed 120-134). A weekly release budget would be more faithful.

Notes on step 5c (2026-12-11, adopted): June net export range −20..+32 -> −16..+22 GW (measured −13..+15). The
market run now curtails 404 GWh in June by itself (was 192), so grid-caused curtailment drops to 153 GWh.
January slightly worse (price MAE +0.5). The January storm days (6-7 Jan, observed 10-30 EUR/MWh, model 63-90) are
unchanged: Germany still imports Nordic/Danish power at the water value (~61) and passes it on to AT, CZ, PL
(85-107 EUR/MWh), so the German price sits at the import price instead of collapsing in the wind surplus.

Sanity week 2025-03-10 on step 5c (no observed data): price 18-107 EUR/MWh, mean 98, no load shedding (step 3a had
70 MWh), grid curtailment 38 GWh, no negative hours. Price is flat: half of the hours between 100 and 106 EUR/MWh.

Notes on step 5d (2026-12-11, not adopted): figure workshop/notes/steps/5d-reservoir-budget/price_by_hour.png. The
budget lifts the price level but not its shape: June gets closer in the evening (and at night), January rises in
every hour, including the nights that are already 30 EUR/MWh too high. In January the Norwegian budget binds
(release 3.3 TWh in 9 days vs inflow 2.4 TWh) and the NO price goes to 107 against a water value of 61, so
demand-proportional release is too tight for Norway in winter. A first version fixed the end state (equality) and
so spilled the Alpine inflow in January; now a lower bound (data/custom_extra_functionality.py,
add_reservoir_min_end_soc), same scores. Price MAE −4 in June, +4 in January: fails the "both weeks" rule.
The real gap in both weeks is the day-night spread (January nights 58-71 observed vs 91-102 model).

Notes on step 5e (2026-12-11, not adopted, group decision): figure workshop/notes/steps/experiments_5d_5e.png.
January nights come down (3:00 from 91 to 81 EUR/MWh, observed 58), but June falls everywhere. Weak point of
the reason: the limits are commercial schedules, the model's border lines carry physical flows including loop
flows, so a per-border commercial limit on physical flows is too tight. 5d and 5e move the two weeks in
opposite directions; combining them because the errors cancel would be fitting to the two training weeks.

Notes on step 5f (2026-12-11, adopted by the rule agreed for the WP1 re-test, "keep the physical version unless
clearly worse in both weeks"; the group may revert): the onshore curve was worse in all four scores. Without
any curve January gets even better (14.3 / 19.8), but June curtailment worse and the offshore curve has its own
reason (wakes, 0.48 -> 0.32 capacity factor), so it stays. Caveat: the re-test was planned after WP4; WP4.5 is
not in yet. Choosing among four ablations on two weeks carries some selection risk; the physical argument
(measured output lacks DSO curtailment) is why the onshore removal is kept, not the score alone.
Sanity week 2025-03-10 on step 5f: price 20-107 EUR/MWh (mean 98), no load shedding, grid curtailment 34 GWh.

Notes on step 6a (2026-12-11, u06): effect within run-to-run noise (a re-run of 5f alone gave Jun curtailment
19.0 instead of 18.7). Waste now 0.8 / 0.7 GW (measured 1.1 / 0.9): at 114 EUR/MWh it sits at its floor. Its
real short-run cost is about 0 (gate fees), not changed here. Kept as a structural fix, not for the score.

Notes on step 6b (2026-12-11, u06): rule fixed before the run (workshop/notes/chp/README.md). January floor
2.5-4.2 GW instead of a flat 3.2, June unchanged at 1.2 GW; scores unchanged within noise. The gap in gas
(January 3.3 vs 8.0 GW measured) lies above the floor, so the floor is not the lever. Kept as structural
(it matters in a cold week; for mid-September it gives 1.2 GW vs 1.5 GW from 3a). Steps 6a and 6b together:
Jan price 17.1 -> 17.1, Jun 19.6 -> 20.0; curtailment 33.9 -> 33.7 and 18.7 -> 18.9.

Notes on step 6c (2026-12-11, u06, not adopted): figure workshop/notes/steps/6c-unit-commitment/compare_6b_6c.png.
Prices by time of day unchanged (January night 83 vs 84 in 6b, observed 64). Unit commitment only removes short
lignite dips and spikes; imports take their place, so the price set abroad stays. Run time three times as long
(6 instead of 2 min for both weeks). Lignite behaves like a switch between its floor (3 GW) and its availability
(14.1 GW): too high in January (measured 10-12 GW), at the floor in June when the model price is too low. The
floors match the measured week minima (3.1 / 2.5 GW). `solve_week.py` passes `linearized_unit_commitment`; without
committable generators that does nothing.

Notes on step 6d (2026-12-11, u06): a correction of 3a, not a new assumption (workshop/notes/price/stats_2024.py).
Lignite availability 14.2 -> 13.5 GW in the model (measured January max 12.6), January lignite 10.1 -> 9.7 GW
(measured 8.4). Lignite floors: January 0.203 -> 0.185 (3.0 -> 2.8 GW, measured week minimum 3.1), June 0.182 ->
0.201 (2.7 -> 3.0 GW, measured mean in negative hours 2.9), September 0.209 -> 0.231. Scores move within noise,
January price bias slightly up (+4.3 -> +5.0: less cheap lignite). Weekly availability from announced
unavailability (REMIT) still open: needs an ENTSO-E API token.

Notes on the merged version (2026-12-11, u06): 6d on top of u05's 6b+4.5+7a changes nothing beyond noise
(Jan 17.1 -> 17.3 price, 5.3 curtailment both; Jun 19.9 -> 20.0, 15.9 -> 16.1). No load shedding. Remaining
gaps: June price bias −13.7 (evenings), negative hours 11 of 32, January nights too high. Merit-order check
(subagent, not yet verified in the model): flat water values cap the June evening; neighbour thermal plants
at 100 % availability on one cost step (~116 EUR/MWh in January); nuclear at 27 instead of ~10 EUR/MWh; waste
priced with the EU ETS although outside it.

Notes on test A (2026-12-11, u06, not adopted): June curtailment by day merged / A / observed: Mon 51/84/61,
Tue 74/88/77, Wed 52/70/47, Thu 18/18/5, Fri 71/71/22, Sat 33/45/6, Sun 18/31/12. Without the cap the grid run
relieved congestion partly by raising southern RES that the market had curtailed at negative prices (rewarded
with 325.8 EUR/MWh in the grid run), which netted against northern curtailment. A shows the model's true
grid-caused curtailment, which is above observed on almost every June day. Likely root cause: model solar
availability about 1.5x measured on every June day (e.g. Mon 432 vs 287 GWh), plus offshore about 20 GWh too
high on Fri 27. Re-test A after a solar availability fix. A first version capped p_max_pu, which hides the
market's curtailment from compute_metrics.py; the cap is therefore a variable bound in the hook.

Notes on step 6h (2026-12-11, u06, not adopted by the group): data and derivation in workshop/notes/solar/. June
price by local time, observed / merged / 6h: night 81/70/74, morning 65/52/65, midday 6/13/28, evening 90/58/66.
The level gets much better (bias −13.7 -> −3.9), but midday becomes too expensive and the negative hours vanish:
with realistic solar the model gets rid of midday power too easily (neighbour plants at 100 % availability,
~37 GW of neighbour pumped storage; merit-order finding 2). The market run curtails 56 instead of 444 GWh, so the
grid run's take-back disappears and the grid-caused curtailment shows (as in test A); Fri 27 stays at 70 GWh.
So solar is not the cause of the Fri/Sat curtailment. Worth re-testing together with 6f (neighbour availability).
