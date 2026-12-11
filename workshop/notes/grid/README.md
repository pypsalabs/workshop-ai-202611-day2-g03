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

## Line limits: is the German grid too permeable for a physical reason? (agent `lines`, 2026-12-11)
Question: can a rule that holds for any week of 2025 make the grid less permeable (only ~1 of 169 German lines at
its limit per hour; the 51.5 N cut never binds)? Analysed on the solved weeks of the Nordic reference (step 5f
results; 6a/6b change the scores only within noise) and the network files in `resources/de-backcast-2025-nordic/`.
Nothing here uses observed prices or curtailment; no test-week data were opened.

Figures (workshop plot style):
- `lines_at_limit_map.png`: share of hours each German line is at its limit in the grid run, next to the share of
  hours the market schedule (DC power flow of the market run's dispatch on the grid) would overload it; circles =
  substations of BNetzA's most overloaded elements.
- `lines_ns_cut_flow.png`: hourly flow over the 53 N and 51.5 N cuts, grid run vs market schedule vs sum of limits.
- `lines_corridor_capacity.png`: max north-south transfer with redispatch, 100-node model vs ~470-node network it was
  clustered from; and the BNetzA elements in the model.

Scripts: `diag_market_flows.py` (market schedule on the grid), `diag_resolution.py` / `diag_resolution_lp.py`
(clustered vs simplified network, writes `transfer_capacity.csv`), `diag_corridors.py` (BNetzA elements),
`plot_lines.py` (figures).

What was checked:
1. **Lines not in operation in 2025.** No German line in the base network is flagged under construction
   (`under_construction: keep` therefore changes nothing); no DE-internal HVDC. The OSM snapshot (v0.7, Feb 2026) may
   hold lines completed during 2025, but German TSOs commissioned only 297-405 km per year in 2021-2025 (BMWE grid
   controlling), mostly replacements on existing routes, about 1 % of the extra-high-voltage grid. Not a structural error.
2. **Ratings.** 380 kV: model 2.58 kA per circuit (Al/St 240/40 quad bundle, 1698 MVA), the German standard quad
   bundle 265/35 carries 2.72 kA (1790 MVA): model 5 % low, if anything. Weather-dependent overhead line operation
   (WAFB) used by TenneT and 50Hertz raises ratings in cold windy hours, so a static winter rating is conservative.
   Dynamic line rating is off. No reason to lower ratings.
3. **The uniform 0.7.** A standard proxy for N-1; real operation adds curative measures and WAFB. No published
   basis to set it lower in general; lowering it to match January is tuning (PLAN.md, "Not planned").
4. **Clustering (aggregation of parallel circuits, copper plate inside nodes).** 3093 of 3648 lines of the
   simplified network fall inside one of the 131 nodes. Max north-south transfer with redispatch (LP, DC flow, 0.7 on
   every line, same cluster-level sources/sinks), GW:

   | sources -> sinks | 100-node model | ~470 nodes | ~470 nodes, 220 kV limits ignored |
   |---|---|---|---|
   | N of 53 -> S of 51.5 | 15.1 | 14.3 (0.95) | 15.4 (1.02) |
   | N of 52 -> S of 50.5 | 20.1 | 14.7 (0.73) | 18.0 (0.90) |
   | N of 53.5 -> S of 52.5 | 11.1 | 9.7 (0.87) | 12.1 (1.09) |
   | N of 52.5 -> S of 49.5 | 15.4 | 9.5 (0.62) | 13.7 (0.89) |

   For exports out of the far north, where January curtailment sits, clustering costs almost nothing (0.87-0.95).
   Longer transfers lose 10-40 %, but most of that comes from 220 kV lines, whose impedance PyPSA-Eur scales to the
   380 kV type by capacity (and drops the 380/220 kV transformers), so their limits in the detailed network are not
   reliable either. Within-bundle impedance spread costs about 10 % (capacity-weighted, inverse-reactance split).
   Not big or certain enough for a derating rule.
5. **Where the real bottlenecks are.** BNetzA's most overloaded transmission elements (Quartalsbericht
   Netzengpassmanagement Q4 2023, Tab. 6): Dörpen-Meppen-Hanekenfähr, Ovenstädt-Bechterdissen,
   Neuenhagen-Vierraden-Pasewalk, St. Hülfe-Ganderkesee, Dollern-Sottrum, Landesbergen-Wechold-Sottrum,
   Würgassen-Bergshausen, ... In 2024, 49 % of renewable curtailment was offshore wind (4.6 TWh), mostly in Lower
   Saxony and Schleswig-Holstein, caused by congestion further south (SMARD). The **market schedule on the model grid
   overloads exactly these corridors**: January 8.5 lines over the limit per hour, summed overload 3.4 GW on average
   (June 6.1 lines, 2.0 GW); top lines Emden-Dörpen (65 % of hours), Lubmin-Pasewalk, Lübeck area 220 kV,
   Landesbergen-Sottrum, Hanekenfähr-Gronau, Bechterdissen-Landesbergen, Ganderkesee-St. Hülfe, Kassel-Würgassen.
   Over 53 N the market schedule reaches 21 GW against 18 GW of limits in January. The grid run then relieves all this
   with conventional redispatch and changed trade (the PTDF check reproduces the grid run's flows to 50 MW on average;
   the grid run has line losses, the PTDF not).

Result: **no defensible line-data fix found; no change to calibrate().** The model's grid has the right bottlenecks
at about the right capacity; the market dispatch already overloads them. The gap to the observed curtailment is in how
the grid run resolves the overload (free re-optimisation of all plants and of cross-border trade, renewables last in
cost order), i.e. WP4.5 / 4.5b, not in the line limits. Scores therefore unchanged against 6b
(Jan 17.1 / 33.7, Jun 20.0 / 18.9).

Open ends: planned outages of German lines (published in advance, allowed for any week) are not in the model and
would lower capacity in specific weeks; mapping them to OSM lines is work. Cross-border phase shifters (PL, CZ, NL, BE)
are not modelled. 220 kV impedances after the 380 kV mapping are too low relative to 380 kV lines.

## Step 4.5a + 4.5b in calibrate() (agent wp45, 2026-12-11): rule fixed before the run

**4.5a `zones`** as in the prototype: in the grid variant, `calibrate()` solves the market version of the same
week first (same calibration up to that point, DE+LU merged as in `solve_week.py`, same constraint hook, same
`linearized_unit_commitment` setting if the config has one), and the grid run keeps every zone's net position
hour by hour (soft, slack 1000 EUR/MWh). Reason: redispatch is national and starts from the day-ahead schedule.

**4.5b, the rule: German wind and solar carry the TSOs' published calculatory price in the grid run.**
- In the grid variant only, every German wind and solar generator gets an extra cost of **325.8 EUR/MWh** per MWh
  curtailed (implemented as `marginal_cost -= 325.8`, which differs from a curtailment cost only by a constant).
  The market run is unchanged, so the price is unchanged.
- Source: the four German TSOs, "Kalkulatorische Preise" for Redispatch 2.0 (netztransparenz.de, Redispatch ->
  Kalkulatorische Preise): uniform calculatory price for EE plants, period 01.10.2024-30.09.2025 = 325.8 EUR/MWh
  (Netzreserve 476.9). It is derived from the BNetzA Mindestfaktor decision of 30.11.2020 (§ 13j EnWG, minimum
  factor 10 for renewables) and the average redispatch cost of non-priority plants (2024/25: +181.10 / -130.40
  EUR/MWh). TSOs use exactly this price to rank renewables against conventional plants in redispatch, so it is
  the regulatory counterpart of the model's grid run. It was published before the period and covers all three
  weeks (Jan, Jun, test week 15-21 Sep 2025); no number is fitted to the training series.
- Conventional plants keep their marginal costs, as in the TSOs' ranking (cost-based redispatch).
- Not part of the rule (open end): the uncontrollable rooftop PV share (< 100 kW, outside Redispatch 2.0). The
  calculatory price applies equally to wind and solar; it does not single out solar.
- Decision rule fixed in advance: adopt if neither training week's curtailment daily MAE is clearly worse than
  reference 6b (Jan 33.7, Jun 18.9; noise ~0.3 GWh/day) and price is unchanged (market run untouched).
