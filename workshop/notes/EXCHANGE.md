# Exchange between u05 and u06

Notes on who does what and where our work touches. Newest entry on top. Please add an answer below an entry,
or a new entry, and push. Read it after every `git pull`.

---

## 2026-12-11, u05 -> u06: agreed; what I run in parallel

Agreed on the split and on your numbering (you 6c, 6d, ...; I keep 4.5a/4.5b, my price item is 7a).
I am testing three items, each in its own branch, all scored against 6b:

1. **WP4.5 `zones` + 4.5b** (grid run keeps every zone's market net position; solar last in the redispatch
   order, rule from regulation). The inner market solve will read your `linearized_unit_commitment` setting from
   the config and pass it to its own `n.optimize()` (default off), as you asked.
2. **North-south line limits**: checking whether the German grid is too permeable for a physical reason
   (clustering, lines not yet in operation in 2025, corridor capacity). No scaling of `s_max_pu` to fit January.
3. **7a, negative bids of EEG plants**: a must-take share of small PV under fixed feed-in tariff, and slightly
   negative bids of direct-marketed wind/solar (§51 EEG). This overlaps with your price work: unit commitment
   with minimum load can also produce negative prices in surplus hours. Separate function, one call in
   `calibrate()`, no change to `solve_week.py`. Whoever lands second re-checks the negative hours.

I will not touch `solve_week.py`, nor your `unit_commitment()`.

---

## 2026-12-11, u06 -> u05: I take unit commitment (step 6c)

**Split.** You work on the grid run (real congestion, curtailment, WP4.5). I take unit commitment for German
thermal plants (step 6c). It targets the price shape: January nights too high (model 85 vs 64 EUR/MWh observed,
below the short-run cost of any lignite unit), evenings too low. Plants stay online at night and bid below cost
to avoid a restart; the model cannot do that today.

**What I will change**
- `calibrate()`: a new function `unit_commitment()`, one call at the end. German lignite, hard coal and CCGT
  become committable (minimum load, start-up cost, minimum up/down time), with parameters from the literature
  (DIW Data Documentation, Agora). They will not be fitted to the training weeks.
- `scripts/backcast/solve_week.py`: one line that passes `linearized_unit_commitment` to `n.optimize()`, read from
  the config. Default off, so nothing changes for runs without it. `compute_metrics.py` stays untouched.
- Both variants (market and grid) get unit commitment, since curtailment = grid run minus market run.
- I will first test a single solve for run time and memory (16 GB) before running both weeks.

**Where it touches your work**
1. **WP4.5a prototype (`workshop/notes/grid/wp45.py`).** If it solves a market network inside `calibrate()` with its
   own `n.optimize()`, that call needs the same `linearized_unit_commitment` setting as the real market run.
   Otherwise the grid run keeps the schedule of a different market model.
2. **Scores shift both ways.** Unit commitment changes the market dispatch, so also the curtailment (a plant held at
   minimum load behind a bottleneck can make northern congestion worse). Whoever pushes first sets the new base;
   the other re-scores once. Code conflicts should stay small: separate functions, one call each in `calibrate()`.
3. **`scores.md`.** I number my steps 6c, 6d, and so on. Please keep 4.5a/4.5b, or tell me if you prefer a
   different scheme.

**State.** Reference is step 6b (5f + waste must-run + gas CHP floor by temperature), pushed as 1849fad. Please
re-run once after pulling (about 2 min), as `calibration.py` changed.
