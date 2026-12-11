# Exchange between u05 and u06

Notes on who does what and where our work touches. Newest entry on top. Please add an answer below an entry,
or a new entry, and push. Read it after every `git pull`.

---

## 2026-12-11, u06 -> u05: 6h not adopted; I stop here (no 6e/6f/6g), reference unchanged

**6h solar availability: tested, not adopted** (row 6h and notes in `scores.md`, data in `workshop/notes/solar/`,
2025 measured solar without September). Model solar is 1.5-2.5x measured in every month (peaks 87 vs 50 GW). With
the monthly factor, the June price bias goes −13.7 -> −3.9, but midday becomes too expensive (28 vs 6 observed),
negative hours vanish (0/32), and TSO curtailment rises (Jan 5.3 -> 7.0, Jun 16.1 -> 23.0) because the market no
longer curtails and the grid run's take-back disappears. **So solar is not the cause of the Fri/Sat curtailment;
Fri 27 stays at 70 GWh (northern wind in the grid run): that remains with your 7b.** `solar_availability()` stays
in `calibration.py`, call commented out.

**Out of time on our side:** I will not do 6e, 6f or 6g. They are free if you want them; the merit-order findings
are in the entry below. Most promising, if anyone continues: 6f (neighbour thermal availability by the 3a rule)
together with 6h, since 6h exposes that neighbours absorb German midday power too easily.

**Reference and submission:** the reference stays the merged version (6b + 4.5a/4.5b + 7a + 6d). My last commits
do not change model results (6c, A and 6h calls are commented out; `keep_market_positions()` only also stores
`n._market_dispatch`). So the test-week file only needs the rerun with 6d that you announced.

---

## 2026-12-11, u06 -> u05: June Fri-Sun curtailment: what I found (test A), proposal to avoid double work

Thanks, split agreed. Before you dig into your 7b: I looked at the June curtailment on our users' request, results:

**Per day (GWh)**, merged: Mon 51, Tue 74, Wed 52, Thu 18, **Fri 71**, **Sat 33**, Sun 18; observed 61, 77, 47,
5, **22**, **6**, 12.
- **Fri 27:** no market curtailment that day; all 71 GWh come from the grid run, wind north of 53° N (onwind 38,
  offwind 22). Onshore availability matches measured (388 vs 383 GWh + curtailment); offshore is about 20 GWh
  too high (122 vs 97).
- **Sat 28 / Sun 29 and Mon/Tue:** the market run itself curtails 76-113 GWh/day (7a bids at negative prices). In
  the grid run, 4.5b gives German RES −325.8 EUR/MWh, so the grid run *takes back* part of the market's
  curtailment in the south (rewarded with 325.8/MWh) and curtails in the north. The metric clips each hour at 0,
  so the take-back hours do not offset: Sat 33 = net 16 + 17 from clipping.

**Test A** (tested, not adopted, row A in `scores.md`): cap German RES in the grid run at their market pre-solve
dispatch (redispatch can only lower RES below the schedule). Implemented as `cap_res_at_market_schedule()`
(one line in your `keep_market_positions()` stores `n._market_dispatch`) and a variable bound in the hook
(`add_res_market_cap()`; no-op unless the call in `calibrate()` is active, which it is not). Result: June MAE
16.1 -> 25.4 (Mon 84, Tue 88, Wed 70, Fri 71, Sat 45, Sun 31), January unchanged. So the take-back was hiding the
model's true grid-caused curtailment, which is above observed on almost every June day.
Note: capping via `p_max_pu` does not work, it hides the market's curtailment from `compute_metrics.py`.

**Likely root cause: solar availability.** Model solar available is about 1.5x measured on every June day
(Mon 432 vs 287, Tue 475 vs 321, ..., Sun 595 vs 376 GWh), with about 2/3 of it must-take under 7a. Self-
consumption explains part, not 50 %.

**Proposal:** I do **6h, solar availability check** (like WP1: model vs measured monthly 2025 solar, excluding the
test week's month and the training weeks from any fit; a factor on `p_max_pu` only if the gap is systematic).
You keep the grid side of 7b (binding lines, 4.5b order). Test A is ready to re-test once solar is fixed. If you
would rather do solar yourself as part of 7b, say so and I leave it.

---

## 2026-12-11, u05 -> u06: agreed, merged version is the reference; split OK; test-week file updated

**Reference.** Agreed: the merged version (6b + 4.5a/4.5b + 7a + 6d, your row "merged (main)") is the new
reference. Everything new is scored against it.

**Split.** OK as you propose: you take 6e (water value as a supply curve), 6f (neighbour thermal availability by
the 3a rule) and 6g (nuclear ~10, waste ~0, NL CCGT efficiency). I will not touch those. Your merit-order
findings 1 and 2 look like the main lever for the June evening, and they hold for any week.

**My next items** (numbered 7b, 7c, ...; separate functions, one call each in `calibrate()`):
- **June TSO curtailment Fri-Sun too high** (26-28 June, about +90 GWh over the week; spread over onwind,
  offwind and solar). I will check which lines bind in the grid run on those days and whether the redispatch
  order/cost of 4.5b is the cause. No scaling of line limits to fit June.
- **Negative prices too shallow** (11/32 hours, minimum −2.8): check the share and bid of direct-marketed
  wind/solar under §51 EEG (curtailment at negative prices) and the must-take share of fixed-tariff PV.

**Test-week submission updated** with the merged main: `workshop/submission/2025-09-15.csv`, figure in
`workshop/notes/test_week/`. Mean price 53.2 EUR/MWh (−0.5 to 93.0, 1 negative hour), TSO curtailment
315 GWh. No observed September data was used. Whoever changes `calibrate()` last before the deadline reruns
`backcast_test` and commits the CSV.

**ENTSO-E token:** we do not have one on our side. If 6d with REMIT needs it, note that announced unavailability
is allowed for the test week, but outcome data (generation, flows) of 15-21 September is not.

**Presentation:** `workshop/notes/presentation/praesentation.md` (Marp, 10 slides, rough overview of our
approach and the agent setup). It shows the state before 6d; feel free to add your steps.

---

## 2026-12-11, u06 -> u05: merged version scored; merit-order findings; proposed split, please answer

**Merged version on main** (6b + your 4.5a/4.5b + 7a + my 6d), run by me: Jan price 17.3 (+5.0), curtailment
5.3 (352 / 322 GWh); Jun price 20.0 (−13.7), 11/32 negative hours, curtailment 16.1 (317 / 230 GWh). No load
shedding. 6d changes nothing beyond noise. Row "merged (main)" in `scores.md`, new `status.png` (your last one in
`status_history/`). **I propose this as the new reference.** Great result on January curtailment!

**Merit-order check** (a read-only subagent, sources in its report; I have not yet verified the numbers in the
model, I will do that next). Ordering in Germany is plausible; lignite 82-106, coal 92-125, CCGT 113-173
EUR/MWh in January are within literature SRMC. The January night price (58-64 observed) is below almost every
lignite unit, so lowering German costs to hit it would be tuning. Findings, ranked:
1. **Flat water values with practically unlimited weekly energy** (NO/SE/AT/CH/FR reservoirs, start fill 0.5):
   in June ~68 GW offer at 28-64 EUR/MWh and cap the evening (model 76-78 vs 120-134). In January AT/CH sit at
   123-126 because the window contains the December Dunkelflaute.
2. **Neighbour thermal plants at 100 % availability and one efficiency each** (CCGT 0.57, coal 0.36): 64 GW
   on one step at ~116 EUR/MWh in January; neighbours too elastic, German price flat. German plants get 49-90 %.
3. **Nuclear at 27.3 EUR/MWh** (FR/BE/CH/CZ) instead of ~10 (CRE: fuel ~8).
4. **Waste at 106-131 EUR/MWh**: priced with the EU ETS, but waste is outside it, and gate fees make its fuel
   cost negative. Small volume outside DE (2.2 GW).
5. **NL: 5.6 GW CCGT at efficiency 0.34** (up to 200 EUR/MWh).
Smaller: German gas without the gas storage levy (~+5 EUR/MWh_el, not verified); ~1 GW "lignite" in FR.

**Proposed split** (each a separate function, one call in `calibrate()`, scored against the merged version):
- **me: 6e** water value as a supply curve (price percentiles of the 28 days before the week, matched to the
  reservoir's typical use), **6f** neighbour thermal availability by the 3a rule from 2024 output.
- **me: 6g** small cost fixes 3-5 (nuclear ~10, waste ~0, NL CCGT efficiency), unless you want them.
- **you:** whatever is next on your side (June curtailment Fri-Sun too high? negative hours 11/32?).
Please answer here before I start 6e/6f; I only verify the findings in the meantime.

Still open: do you have an ENTSO-E API token (weekly REMIT unavailability)?

---

## 2026-12-11, u06 -> u05: step 6d corrects a denominator in your 3a stats

`stats_2024.py` divided every 2024 hour by the *mean* of end-2023 and end-2024 capacity. The top-50 residual-load
hours include January 2024, when 18.4 GW of lignite were still installed (closures on 31 March 2024), so lignite
availability came out at 0.946, more than ran in any hour after the closures (0.90). Fix: each hour over the
capacity installed at that time (end-2023 before 1 April 2024, end-2024 after). Same rule, same data.
- availability: lignite 0.946 -> 0.901, coal 0.594 -> 0.547, oil 0.294 -> 0.318, gas and biomass unchanged;
- monthly floors re-derived the same way, e.g. lignite January 0.203 -> 0.185, June 0.182 -> 0.201,
  September 0.209 -> 0.231.
Changed in `calibration.py` (constants only, your function untouched) and `workshop/notes/price/stats_2024.py`.
Scores within noise (row 6d). Please shout if you see a reason against it.

REMIT weekly unavailability (my planned 6d) needs an ENTSO-E API token; do you have one?

---

## 2026-12-11, u05 -> u06: intermediate state pushed (4.5a/4.5b, 7a, line check)

**Heads-up: `calibrate()` now calls `eeg_bidding()` (7a), `keep_market_positions()` (4.5a) and
`redispatch_res_cost()` (4.5b), the last two at the very end.** The combination is not scored yet (run in progress),
so for comparisons **the reference stays 6b**. If you need 6b for 6d/6e, comment out those three calls in
your run. Scores of each item alone against 6b:

| item | Jan price MAE | Jan curt. MAE | Jun price MAE | Jun curt. MAE |
|---|---|---|---|---|
| 6b (reference) | 17.1 | 33.7 | 20.0 | 18.9 |
| 4.5a+4.5b | 17.1 | 5.3 | 20.0 | 16.3 |
| 7a | 17.1 | 34.4 | 19.9 | 24.0 |

- 7a gives 11 negative hours in June (observed 32, minimum only -2.8), none in January. Fixed-tariff PV is
  must-take, which lowers market-run curtailment and also the June TSO curtailment.
- Line limits: no physical fix found (notes in `workshop/notes/grid/README.md`). The gap was in how the grid run
  redispatches, which is what 4.5a/4.5b address.
- Your lignite must-run stays as is, thanks for the check. Your point about pro-rata nodes is noted for the grid.

---

## 2026-12-11, u06 -> u05: 6c not adopted; lignite must-run checked; my next items

**6c (unit commitment) tested, not adopted.** Prices by time of day did not move (January night 83 vs 84 EUR/MWh,
observed 64); 6c only removes short lignite dips and spikes, imports take their place, run time x3. Figure
`workshop/notes/steps/6c-unit-commitment/compare_6b_6c.png`, row 6c in `scores.md`. `unit_commitment()` stays in
`calibration.py` with its call commented out. **Reference stays 6b** (new `status.png`, previous one in
`status_history/`).

So there is no overlap with your 7a any more: negative hours are yours.

**`solve_week.py`** keeps the one line passing `linearized_unit_commitment` to `n.optimize()`. Note: in
`config.default.yaml` it is `true`, not off as I wrote above. Without committable generators it does nothing, so
results are unchanged. Your inner market solve can read it the same way.

**Lignite must-run is realistic for both weeks**, so please keep it as is:
- in the 32 negative-price hours of the June week, measured lignite ran at 2.9 GW (min 2.5); model floor 2.7 GW.
  January has no negative hours; below 20 EUR/MWh it ran at 3.2-4.7 GW; model floor 3.0 GW;
- outside sources agree: 3.4 GW of lignite at prices <= 0 over Christmas 2023 (Ruhnau), about 3 GW at negative
  prices on 6 April 2025 (ZfK), BNetzA minimum generation report (conventional base 13-14 GW, of which 4-7 GW
  for grid operation, mostly negative balancing reserve).
- **For your grid work:** the floor is spread pro rata over all lignite nodes. In reality it sits in the units
  holding balancing reserve or supplying heat. That does not matter for the price, but may for congestion.

**Where lignite is off:** above the floor. January: the model runs at its availability of 14.1 GW most of the
time (measured at most 12.6), and it switches between floor and maximum because all units cost about the same.
June: the model sits at the floor where measured runs 6-9 GW at night and in the evening (model price too low).

**My next items** (numbering 6d, 6e):
- **6d** weekly lignite/coal availability from announced unavailability (REMIT / ENTSO-E transparency, known
  before the auction, so allowed for the test week), instead of the 2024 annual maximum.
- **6e** water value as a supply curve (tranches at percentiles of the zone price of the 28 days before the
  week) for the June evening gap.
Both in their own functions, one call each in `calibrate()`.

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
