# WP4 / WP4.5 grid diagnosis

Analysed run: `results/de-backcast-2025` with WP1 + WP2 + WP3 (3a–3c), the state of
`workshop/notes/status_de-backcast-2025.png`. Training weeks only; the observed curtailment is used as a
diagnostic, nothing is fitted to it.

Scripts (repo root, pixi env):
- `diag_grid.py <results dir> <monday>`: curtailment by carrier and region (grid and market run), saturated
  German lines, the north–south cut at 51.5° N, net export grid vs market, redispatch by carrier.
- `diag_wind_avail.py <results dir>`: model wind available after WP1 vs measured output plus observed TSO
  curtailment, daily.
- `wp45.py`, `run_proto.py`: prototype of step 4.5a (grid run keeps market trade), see PLAN.md.

## January 6–12 (curtailment model 73 GWh, observed 322 GWh)
- All grid-run curtailment is north of 52° N: onshore 38, offshore 28, solar 7 GWh. Market run: 0.
- Wind available ≈ measured + curtailed (daily GW, 6–8 Jan: 43/43/28 vs 46/43/30). Not a wind shortage.
- Only 7 of 170 inner lines ever saturate, mainly near 53° N (Hamburg/Lower Saxony). North–south cut over
  51.5° N: 17 lines, limit 37.9 GW (s_max_pu 0.7), flow max 14.2 GW, never ≥ 90 %.
- Grid vs market: lignite −112, coal +45, CCGT +37 GWh; net export 5.8 vs 7.0 GW (mean |diff| 2.0 GW).
- 605 MWh of load shedding in both runs.

## June 23–29 (curtailment model 594 GWh, observed 230 GWh)
- Grid-run curtailment: solar 322, onshore 255, offshore 177 GWh; the market run itself curtails 160 GWh.
  Solar curtailment is spread over the north (175), middle (106) and south (42).
- Net export grid −2.3 vs market +1.3 GW (mean |diff| 4.9 GW): the grid run swaps German renewables for
  imports. CCGT +64, lignite +52 GWh in the grid run.
- Saturated lines: southern Bavaria/Baden-Württemberg (48° N, 688 MW lines) and the north (52–53.5° N).

## Conclusion
The grid run is a full European re-optimisation; real redispatch starts from the market schedule with the
cross-border exchange fixed. This is step 4.5a in PLAN.md.

## Prototype 4.5a on the Nordic reference (step 4n), grid run re-solved, market run unchanged
Curtailment, model vs observed (GWh); daily values Mon–Sun:

| week | variant | week total | daily MAE | daily corr. | trade slack used |
|---|---|---|---|---|---|
| Jan | reference 4n | 4 / 322 | 45.4 | 0.44 | – |
| Jan | keep trade | 617 / 322 | 42.7 | **0.86** | 106 GWh |
| Jun | reference 4n | 422 / 230 | 28.4 | 0.55 | – |
| Jun | keep trade | 1205 / 230 | 139.3 | 0.51 | 922 GWh |

- Jan daily: keep trade 231/162/118/3/2/83/17 vs observed 73/103/91/1/4/46/3. The pattern is now right (the
  storm days and Saturday), but the level is about 2× too high.
- June: the market's midday exports (2.7× the measured, see workshop/notes/price/exports.md) are pushed
  through the German grid. That cannot work physically (922 GWh of slack), and the grid run curtails
  instead.
- Reading: the mechanism is right, but it passes the market run's export error straight into
  curtailment. It should only go in after the exchange is fixed (neighbour nuclear must-run and border
  limits, agent `exchange`), then be re-tested. The slack cost could then become a countertrading cost
  (cross-border redispatch is possible in reality, at a price) rather than a penalty.

## WP4.5a prototype results on the Nordic reference 4n (2026-12-11)
Re-solve of the grid variant only (`run_proto.py`, `WP45_MODE=border|net|zones`), scored against the 4n market run.
Figure: `wp45.png` (`plot_wp45.py`). Scores per mode in `proto/de-backcast-2025-nordic/<mode>/scores_*.csv`.

| mode | what is pinned (soft, 1000 EUR/MWh slack) | Jan GWh (daily MAE, corr) | Jun GWh (daily MAE, corr) | slack Jan / Jun GWh |
|---|---|---|---|---|
| reference 4n | nothing | 4 (45.4, 0.44) | 422 (28.4, 0.55) | – |
| border | DE-LU flow to each neighbour | 617 (42.7, 0.86) | 1205 (139.3, 0.51) | 106 / 922 |
| net | DE-LU net position only | 4 (45.3, 0.53) | 211 (18.4, 0.56) | 0 / 39 |
| zones | net position of every zone (DE+LU one zone) | 556 (33.6, 0.85) | 1263 (147.6, 0.71) | 139 / 1236 |
| observed | | 322 | 230 | |

Reading:
- `net` lets the grid run redispatch plants in the neighbours (cross-border redispatch), so the German
  congestion is solved abroad; January stays empty. Its good June score is luck of that freedom, not a mechanism.
- `zones` is the physically right rule (redispatch is national, every zone keeps its market position, flows
  per border follow physics). It hits the January storm pattern (corr 0.85) but overshoots both weeks.
- In June the market's net positions cannot be carried by the grid at all (slack 1236 GWh): the market run
  exports up to 36 GW at noon (measured max ~15 GW, `workshop/notes/price/exports.md`). Pinning a wrong
  schedule amplifies its error.

Decision: not adopted yet. First make the market's trade realistic (reservoir water values, neighbour nuclear
must-run, efficiency spread abroad: exports.md causes 1-3), then re-run `zones`.

### Re-run of `zones` on step 5c (market trade more realistic: reservoir water values, neighbour nuclear, DK/CH limits)
Figure `wp45_zones_5c.png`, scores in `proto/de-backcast-2025-nordic/zones_5c/`.

| | Jan GWh (daily MAE, corr) | Jun GWh (daily MAE, corr) | slack Jan / Jun GWh |
|---|---|---|---|
| reference 5c | 5 (45.3, 0.43) | 153 (20.0, 0.30) | – |
| zones on 5c | 467 (25.0, 0.77) | 925 (99.3, 0.58) | 150 / 349 |
| observed | 322 | 230 | |

- January: much better than on 4n (MAE 33.6 -> 25.0); the storm days are found, Monday still overshoots.
- June: slack down from 1236 to 349 GWh (the market schedule is now nearly feasible), but curtailment 4x too high.
  Grid minus market: solar 503, onshore 258, offshore 254 GWh; redispatch up: coal +547, CCGT +395, lignite +161.
- Half of the June overshoot is solar. That is step 4.5b in PLAN.md (solar mostly distribution-connected and not
  in the TSO series; §13 EnWG / Redispatch 2.0 curtails renewables only with a minimum factor). Needs a decision
  by the group on how to express it (non-curtailable rooftop share vs a curtailment cost from the regulation).

### Re-run of `zones` on step 5f (onshore wind curve dropped)
Figure `wp45_zones_5f.png`, scores in `proto/de-backcast-2025-nordic/zones_5f/`.

| | Jan GWh (daily MAE, corr) | Jun GWh (daily MAE, corr) | slack Jan / Jun GWh |
|---|---|---|---|
| reference 5f | 85 (33.9, 0.68) | 154 (18.7, 0.35) | – |
| zones on 5f | 589 (38.1, 0.89) | 951 (102.9, 0.68) | 193 / 390 |
| observed | 322 | 230 | |

With more onshore wind available, `zones` now overshoots both weeks (about 1.8x in January, 4x in June), while the
daily pattern is the best so far (corr 0.89 / 0.68). Taken alone, it is not an improvement. It needs a
redispatch order (4.5b) that lowers conventional plants before renewables, and solar mostly not counted.
