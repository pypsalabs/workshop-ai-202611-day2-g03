# German exports in the model: diagnosis (2026-12-11)

Run analysed: current reference + WP3 thermal availability (uncommitted state at 10:10), `market` variant.
Script: `exports.py <monday>`. Measured: Energy-Charts "Cross border electricity trading" of the training weeks.

## What is odd

| | Jan model | Jan measured | Jun model | Jun measured |
|---|---|---|---|---|
| net export, mean GW | 6.6 | 2.3 | 2.0 | 0.7 |
| range GW | -9 .. +19 | -10 .. +11 | **-20 .. +36** | -13 .. +15 |
| midday (12 UTC) / night (20 UTC) | 9.6 / 5.2 | 2.2 / 2.2 | **23.6 / -11.6** | 8.9 / -3.8 |

June: the daily swing is about 2.7x too large. January: Germany exports ~10 GW every night, ~3x too much.
Border limits are almost never binding (only BE ALEGrO and DK), so the flows are set by the neighbours' supply side.

## Causes

1. **Neighbour nuclear is fully flexible** (`p_min_pu = 0`, mc 27 EUR/MWh). In June it backs off at noon to take
   German solar: FR 47 -> 13 GW, BE, CH, CZ to 0. Real FR modulates a few GW, BE/CH/CZ run flat. The neighbours act
   as a sink for ~20 GW of German midday surplus, so the German price never goes negative (noon ~14 EUR/MWh)
   and the market sheds almost no RES by itself.
2. **Neighbour thermal plants have one cost per carrier, no efficiency spread**: PL coal 18.5 GW all at 115.9,
   all neighbour CCGT at 116.9, neighbour lignite (eff 0.33) at 121.8 *above* coal, so PL and CZ lignite
   (7.0 + 7.1 GW) produce nothing in January. Every German coal/lignite unit (92-114) is cheaper than every
   neighbour thermal unit, so Germany exports its coal at night. Real: PL/CZ lignite runs baseload.
3. **Neighbour storage is large** and cyclic over 9 days: AT PHS 6.1 GW with 344 h, CH 4.4 GW with 56 h, plus
   CH/AT/FR reservoirs. These shift German noon surplus to the night (AT+CH PHS: -9 GW noon, +4.6 GW night).
4. Smaller: border line capacities are physical (x 0.7), e.g. DE-CH 14 GW, DE-NL 9.5 GW, DE-AT 7 GW, well above
   2025 NTC / flow-based trade limits. Not binding now, but will be once 1-3 are fixed.
5. The truncated neighbourhood (no NO, SE, GB, IT, ES) means FR, CH, AT can only balance with DE.

## Candidate fixes (reasons that hold for any week)

- Nuclear must-run in the neighbours: `p_min_pu` near the 2024 monthly minimum output share (data before 2025).
- Neighbour lignite at short-run mining cost (as `lignite_fuel_cost()` now does), and an efficiency spread for
  neighbour coal/gas (age-based, or a fixed spread) so the merit order has steps.
- Trade limits from JAO / ENTSO-E NTC of 2024 or the auction day (allowed) on the border lines.
- Check neighbour PHS `max_hours` (AT 344 h).
- Do not fit to the measured exchange; it is a diagnostic only.
