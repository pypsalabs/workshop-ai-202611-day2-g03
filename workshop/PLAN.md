# Plan: calibrating the 2025 German backcast (workshop 2, group g03)

## Context
Goal: make the PyPSA-Eur backcast of 2025 Germany match two observed quantities.
1. The hourly day-ahead price of DE-LU (`price_mae`).
2. The daily grid-caused wind and solar curtailment (`curtailment_daily_mae_gwh`).

We tune on two training weeks (2025-01-06 and 2025-06-23) and hand in predictions for the test week (2025-09-15), which only the organisers score. Every change must be justified physically or economically for *any* week of 2025. Fitting to the observed training series overfits. Test-week outcomes are strictly off-limits.

**State now:** `workshop/calibration.py` is empty (baseline). The repo is clean on `main`, and the origin is `pypsalabs/workshop-ai-202611-day2-g03`. On the agent hub, `probe` is idle and there are no handoffs yet. One round of solves takes about 2 min (`agent-run backcast_all -c4 --configfile config/config.backcast.yaml`).

**Baseline scores**

| week | price MAE | price bias | curtailment MAE | model / observed curtailment (GWh) | negative-price hours (model / observed) |
|---|---|---|---|---|---|
| Jan | 22.2 | +3.0 | 20.4 | 237 / 322 | 0 / 0 |
| Jun | 18.7 | −4.3 | 72.5 | 736 / 230 | 0 / 32 |

**What the baseline plots show**
- The price is too flat: no evening peaks (observed 120–250), never negative, and far too high on the windy 6 Jan.
- In June, curtailment is 3× too high, in tall solar-shaped midday peaks of up to 23 GW. The observed curtailment is flat and follows the wind.
- In January, curtailment is too spiky and too short. The observed curtailment persists over long stretches.

**Decided with the user:** both group members work through the packages together and in order, starting with WP1 (wind). Commit after each package, so the partner can pull, and pull before each push.

## Approach: hypothesis-driven work packages in `calibrate()`, one at a time
Each package has a reason that holds for the whole year. For each one: apply it, run a round, and record both weeks' scores plus diagnostics (dispatch by carrier, line loading). Keep it only if it helps *both* weeks, or helps one for an explainable reason without hurting the other. Commit after each kept change.

### WP1. Wind availability (the lead named in BACKCAST.md; affects both targets)
- **Offshore:** reallocate DE offshore `p_nom` from Baltic nodes to North Sea nodes according to the real farm locations (public data, about 8.0 GW North Sea and 1.6 GW Baltic). Then scale the offshore `p_max_pu` so the capacity factor goes from about 0.48 to about 0.32, for example with a wake/loss curve that depends on wind speed.
- **Onshore:** map the hourly capacity factor through a flattening curve: lower the top end (78% → about 58%), slightly raise the low end.
- Fit both curves on measured 2025 output *excluding September*. Use only losses that are not curtailment (wakes, outages), because otherwise the curtailment the grid run should produce gets removed.
- This is fast (seconds per solve). The alternative is to change turbines or set `smooth: true` in the `renewable:` config, which takes about 15 min of rebuild per change with `-c2`. Only try that if the curve approach proves insufficient.
- **Expected effect:** lower January price error on windy days, less curtailment overall.

**Status of WP1 (decided 2026-12-11): kept.** Code in `calibrate()` (commit 6e61da6), derivation in `workshop/notes/wind/`, scores in `workshop/notes/scores.md`.
- Price: correlation is better in January (0.83 → 0.91), but MAE is worse (22.2 → 25.6), also with the bias removed.
- Curtailment: almost none left in January (36 vs 322 GWh). The June pattern follows solar (daily correlation 0.71 → 0.34).
- Why we keep it: the baseline matched January curtailment because too much wind met a too-permissive grid. Errors that cancel like this need not cancel in the test week. The remaining errors have their own causes: the price level (WP2), price formation in surplus hours such as 6 January (WP3), and the grid (WP4).
- Offshore relocation: final.
- Onshore curve: kept.
- **Offshore curve: provisional.** It caps storm hours at about 0.63, an artefact of the model's profile plateau.
- **Re-test rule, agreed in advance:** after WP2–WP4, run once with and once without the WP1 parts. Keep the physical version unless it is clearly worse in *both* weeks. If the offshore curve is the problem, fix the profile instead (another turbine, about 15 min rebuild) rather than drop it.

### WP2. Fuel and CO2 prices (price level)
- Use actual 2025 prices. Monthly gas prices (TTF, about 36–40 EUR/MWh_th rather than 42.9), coal (API2), and the monthly EUA price rather than a flat 74.
- Either use monthly values in `calibrate()` keyed on the week's month (they are known before the auction, so allowed), or set `conventional: dynamic_fuel_price: true` (about 3 min).

**Status of WP2 (decided 2026-12-11): kept,** together with WP1 as the new reference model. Code: `fuel_prices()` in `calibrate()`, scores in `workshop/notes/scores.md` (step 2).
- Monthly 2025 prices in nominal EUR, per hour by its month, all countries: TTF, South African coal and Brent (World Bank, in `data/`), ECB USD/EUR, EUA monthly mean of the primary auctions. Not `dynamic_fuel_price`: it deflates to EUR 2020 and smooths over a centred 6-month window, which would pull October–December into September.
- June price bias goes to about 0 (−1.5 → +0.1). January is now 19 EUR/MWh too high (bias +7.4 → +19.1). Gas really was that expensive in January (48 EUR/MWh_th), so the gap points to missing cheap supply in the model: imports, lignite availability (flat at about 10 GW in the model), lignite costlier than coal (114 vs 108 EUR/MWh), plant efficiencies. That is WP3, not a reason to change the fuel prices.

**Reference model since 2026-12-11: the Nordic variant with WP3 3a-3c (step 4n)** (WP1 + WP2 + NO/SE with water value + WP3 3a-3c; `workshop/notes/nordic/README.md`, scores step 4n). Adopted with the user on 2026-12-11 although the June price got worse (MAE 26.8, bias −15): the parts each have a reason for any week, and the June evening gap (NO/SE setting the price at a flat water value) is an open WP3 question, not a reason to drop them. Every run, and the hand-in, now uses both config files:

    pixi run snakemake backcast_all -c2 --configfile config/config.backcast.yaml config/config.nordic.yaml
    pixi run snakemake backcast_test -c2 --configfile config/config.backcast.yaml config/config.nordic.yaml   # at the end
    pixi run python workshop/notes/plot_status.py --title "..."   # status.png = reference; old plot goes to status_history/

Results are in `results/de-backcast-2025-nordic/`. The old reference `de-backcast-2025` stays for comparison. `-c2` because the Nordic build needs more memory.

**Update 2026-12-11 (u06): reference = step 6b** = 5f + 6a waste incineration as must-run + 6b gas CHP floor by daily temperature (`waste_must_run()`, `chp_gas_floor()`, derivation in `workshop/notes/chp/README.md`). Scores unchanged within noise (Jan 17.1 / 33.7, Jun 20.0 / 18.9); adopted for their reasons, not the score. The January gas gap (3.3 vs 8.0 GW) lies above the floor: next candidates are unit commitment (6c) or a CHP heat credit.

**State 2026-12-11, 11:50: reference = step 5f** (4n + 5a Alpine/French reservoir water value + 5b neighbour
nuclear availability and must-run from 2024 + 5c DK/CH border trade limits + 5f onshore wind curve dropped).
Scores in `workshop/notes/scores.md`: Jan price MAE 17.1 (bias +4.5), curtailment MAE 33.9 (85 / 322 GWh); Jun
price MAE 19.6 (bias −12.5), curtailment MAE 18.7 (154 / 230 GWh). Status plot `workshop/notes/status.png`.

Open, in order of expected effect:
1. **WP4.5a `zones`** (grid run keeps every zone's market net position) fixes January curtailment (MAE 45 -> 25,
   corr 0.77) but June is 4x too high, half of it solar -> needs **4.5b** first (group decision how: non-curtailable
   distribution-connected solar share, or a curtailment cost derived from the Redispatch 2.0 minimum factor).
   Prototype `workshop/notes/grid/wp45.py`, results in `workshop/notes/grid/README.md`.
2. **Flat price** (June evening ~70 vs 120-134 observed, March half the hours at 100-106): reservoirs at a flat water
   value with a half-full 600 h store are an unlimited supply at that price, plus ~37 GW of neighbour pumped storage.
   Tried: a weekly release budget proportional to demand (step 5d): lifts the level, not the shape; −4 June,
   +4 January; not adopted. The gap is the day-night spread, also in January nights.
3. **January storm days** (6-7 Jan, observed 10-30, model 63-90): Germany imports Nordic/Danish power at the water
   value and passes it to AT/CZ/PL. Tried: per-border Core limits from 2024 schedules (step 5e): January −3.6,
   June +1.9; not adopted (commercial limits on physical flows). A flow-based (PTDF) Core constraint would be the
   faithful version.
4. **Negative prices** (0 vs 32 hours in June): the market run now sheds 404 GWh in June itself, so the price sits at
   0; negative values need negative bids of EEG direct-marketed plants.
5. ~~WP1 re-test~~ done (step 5f): onshore curve dropped, offshore curve and relocation kept. Then the test week
   run and hand-in.

### WP3. Price shape: peaks and negative prices
- **Negative prices:** renewables under the market premium (EEG) bid below zero. Plausible fixes are a negative marginal cost for subsidised wind and solar, and must-run or minimum output for CHP, biomass and lignite (`p_min_pu`). These are what make the price go negative in surplus hours.
- **Evening peaks:** thermal plants are 100% available with no start-up costs. Ideas:
  - planned or forced unavailability (`p_max_pu` < 1, for example 0.85–0.9 for thermal plants, or ENTSO-E/EEX announced outages);
  - a markup on OCGT and oil, or efficiency spread within carriers so the merit order has steps;
  - adding the missing large batteries or home storage (about 2 GW / 3 GWh in 2025).
- Check imports and exports. The neighbours are truncated (no NO, SE, IT), which may cap prices; consider fixed exchange profiles only from data published before the auction.

### WP4. Grid curtailment pattern (mainly June)
- The cause of the midday solar curtailment is probably that most solar is distribution-connected and is *not* curtailed by TSOs (the observed series covers TSO orders only), plus the 70% `s_max_pu` limit.
- Candidates:
  - exempt or partly exempt rooftop and distributed solar from the curtailment counted in the grid run. For example, model solar as non-curtailable in the grid variant, or give it a higher curtailment cost than wind, which reflects the redispatch cost order (§13a EnWG: renewables last, with compensation);
  - review `s_max_pu` (for example 0.7 → 0.8–1.0, or seasonal: higher in winter because of cooler lines);
  - account for redispatch reality, where conventional plants are re-dispatched before renewables. This may need a cost on curtailment in the grid run (a small positive cost in the market run does not change the price).
- The curtailment metric is defined as grid run minus market run, so the definition in `compute_metrics.py` must not change.

### WP4.5. Grid run keeps the market's trade (redispatch from the market schedule)
State after WP1–WP3 (`status_de-backcast-2025.png`): curtailment Jan 73 / 322 GWh (far too low), Jun 594 / 230 GWh (far too high, solar 322 of it). Diagnosis in `workshop/notes/grid/README.md` (scripts `diag_grid.py`, `diag_wind_avail.py`):
- **The wind is not the cause in January.** On the storm days 6–8 Jan the model has 43 / 43 / 28 GW of wind available, against 46 / 43 / 30 GW measured plus TSO-curtailed. The energy is there; the grid run absorbs it.
- **The grid run is too free.** It re-optimises all of Europe from scratch, including cross-border trade. January: it mostly cuts lignite (−112 GWh) and shifts exports; the north–south cut over 51.5° N never binds (max 14 of 38 GW). June: it changes DE-LU's net exchange by 4.9 GW on average against the market run (net export −2.3 vs +1.3 GW) and then curtails German solar and wind.
- **In reality**, TSOs redispatch after the day-ahead auction. The scheduled exchange with each neighbour is fixed by then, so congestion inside Germany has to be relieved by German plants and curtailment. This holds for any week. It is one of the organisers' "hard" nudges ("grid run keeps market trade", "redispatch from market schedule").

**Step 4.5a, keep market trade.** In the grid variant, `calibrate()` first solves the market version of the same network (same calibration, zone merged as in `solve_week.py`, same constraint hook). The grid run then keeps DE-LU's net exchange with every neighbour at the market result, hour by hour. The constraint is soft, with slack at 1000 EUR/MWh, and slack use is reported. This costs one extra market solve per grid solve (about 20 s, 1.2 GB). The workflow and `compute_metrics.py` are untouched. Prototype: `workshop/notes/grid/wp45.py` and `run_proto.py` (re-solves only the grid variant, writes nothing into results/).
- Expected: more curtailment in January (the north has to be relieved inside Germany). In June the direction is open: imports can no longer replace German solar, but the market's large noon exports must now cross the German grid.
- **Prototype result (Nordic reference 4n, see `workshop/notes/grid/README.md`):** January 4 -> 617 GWh (observed 322), daily correlation 0.44 -> 0.86; June 422 -> 1205 GWh (observed 230), with 922 GWh of trade slack. The mechanism matches the January pattern, but it turns the market's export error (midday exports 2.7x the measured) into curtailment. **Not adopted yet:** re-test after the exchange fix (WP-X: neighbour nuclear must-run, border limits). Then consider a countertrading cost for the slack instead of a penalty.

**Step 4.5b, only if June solar curtailment stays too high: solar last in the redispatch order.** Most solar is distribution-connected and is curtailed by DSOs, which the observed series does not cover. In addition, §13 EnWG/Redispatch 2.0 curtails renewables only when it relieves the line much more than conventional plants would (BNetzA minimum factor 10). This could become a curtailment cost on solar in the grid run only. The factor would come from regulation, not be fitted to the training weeks.

**Not planned:** lowering `s_max_pu` or line ratings until January matches. That would be tuning to the training series, and it pushes June up.

### WP5 (optional, later). Structural changes
Line ratings, node count, and `smooth: true` profiles. Each takes about 15 min with `-c2` and goes through the agent-run queue.

## Working practice
- **Overfitting guard:** besides the two training weeks, solve 1–2 extra weeks without observed data (for example 2025-03-10 or 2025-11-03) as a plausibility check that nothing explodes: no load shedding, sensible price range. Never open September outcomes.
- **Before each edit of `workshop/calibration.py` or the config:** `agent-status working`, then `agent-post`. Structure `calibrate()` into named helper functions per WP so the two group members can merge cleanly.
- Commit small, then `git pull --rebase` before pushing. Push only when the user says so.
- Keep a short scoring log, one row per change with the reason and both weeks' scores, for example `workshop/notes/scores.md`.
- Figures use the plot-style skill (`workshop/plotstyle/`).
- **At the end:** run `agent-run backcast_test -c4 --configfile config/config.backcast.yaml`, check `workshop/submission/2025-09-15.csv` (168 rows), commit and push, then write a handoff note.

## Critical files
- `workshop/calibration.py`: the main lever.
- `config/config.backcast.yaml`: capacity targets and fuel price options (or our own overlay config listed after it).
- `scripts/backcast/solve_week.py`: how `calibrate` is called (line 145) and the market-zone merge happens afterwards.
- `scripts/backcast/compute_metrics.py`: metric definitions (read-only for us).
- `data/custom_extra_functionality.py`: our own constraints, if needed.
- `results/de-backcast-2025/backcast/metrics_summary.csv` and `weeks/*/comparison.png`: the output after each round.

## Verification per step
1. `~/agent-hub/bin/agent-run backcast_all -c4 --configfile config/config.backcast.yaml`
2. Compare `metrics_summary.csv` with `workshop/backcast-baseline/metrics_summary.csv`. Look at `comparison.png` for both weeks. Check that `load_shedding_*` has not grown.
3. Solve an extra unscored week as a sanity check.
