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
