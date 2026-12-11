# Step 7a: bidding of German wind and solar under the EEG (`eeg_bidding()`)

Agent `negbids`, 2026-12-11. All numbers below were fixed before the first run and come from rules
and statistics of 2024 or months before September 2025. Nothing is fitted to the training weeks.

## Why

As built, every German wind and solar generator bids 0.01-0.015 EUR/MWh and is fully curtailable. It is
always the cheapest sink, so the German price can never go below about 0 (June week: 32 negative hours
observed, min -32.75, model 0.015 in 28 of them). Real bids depend on how a plant is paid.

## Rule

Each German solar, onshore and offshore generator is split into tranches with the same bus, carrier and
profile; only `p_nom` (share) and the bid differ. Same in both variants.

| Payment | Bid (EUR/MWh) | Source of the rule |
|---|---|---|
| Fixed feed-in tariff (PV < 100 kW), not remote-controllable | -500 (price-independent; SDAC floor) | § 2 (2) EEV: TSOs sell the forecast volume price-independently |
| Fixed feed-in tariff, remote-controllable | -150 since 25 Feb 2025 (before: -500) | § 5 EEV as amended by the Solarspitzengesetz (25 Feb 2025): random price limits between -200 and -100, mean -150 |
| Market premium (Marktprämie), cohort c | -(1 - s_c) x max(0, AW_c - MW_prev) x 10 | direct marketers bid "slightly below minus the expected premium" (BMWK Monitoring der Direktvermarktung 2024, ch. 3.4); § 51 EEG removes the premium in long negative runs |
| Other direct marketing (PPA, post-EEG), MP since 25 Feb 2025 | ~0 (unchanged) | no premium at negative prices (BMWK report: "positive Preise nahe null") |

- `MW_prev`: monthly market value (Monatsmarktwert, netztransparenz.de) of the previous month, which is
  published before the auction. January week: Dec 2024 (solar 11.171, onshore 7.237, offshore 8.077 ct/kWh);
  June week: May 2025 (1.997 / 6.171 / 6.338); test week: Aug 2025 (3.832 / 6.824 / 6.689).
- `s_c`: share of negative hours that lie in runs long enough to cancel the premium under the cohort's § 51
  rule. Risk-neutral marketer: in a negative hour it expects the premium with probability 1 - s. From the
  2024 DE-LU day-ahead prices (Energy-Charts / SMARD, 457 negative hours; matches the BMWK table: 86 % in
  runs >= 4 h, 62 % >= 6 h): runs >= 6 h 0.613, >= 4 h 0.851, >= 3 h 0.930. Plants commissioned before 2016
  have no § 51 rule (s = 0); since 25 Feb 2025 every negative quarter-hour cancels it (s = 1).
- Cohorts and § 51 rule: before 2016 none; 2016-2020 6 h (EEG 2014/2017); 2021-2022 4 h (EEG 2021);
  2023-24 Feb 2025 3 h (EEG 2023); since 25 Feb 2025 quarter-hour (Solarspitzengesetz).

### Capacity shares (share of each technology's German capacity, mid-2025)

Market premium capacity per technology: netztransparenz monthly data as published by Next Kraftwerke
(June 2025: solar 30.3, onshore 50.2, offshore 6.6 GW). Other direct marketing: total 26.7 GW (June 2025),
of which onshore about 14 GW (Energie & Management monthly reports), offshore about 3 GW (total minus MP),
so solar about 9 GW. Fixed tariff = rest (installed solar mid-2025 about 108 GW: end 2024 99.9, end 2025
117.7, BNetzA). Split of MP capacity by commissioning cohort from annual additions (onshore: Deutsche
WindGuard 2016-2025; solar: rough split of the MP total, see open points).

| Technology | fixed (-500) | fixed-ctrl | MP <2016 | MP 2016-20 | MP 2021-22 | MP 2023-Feb 25 | rest (~0) |
|---|---|---|---|---|---|---|---|
| Solar | 0.48 | 0.16 | 0.056 (AW 12.0) | 0.056 (6.5) | 0.046 (6.0) | 0.097 (6.0) | 0.105 |
| Onshore | - | - | 0.32 (8.9) | 0.22 (7.8) | 0.066 (6.3) | 0.115 (7.5) | 0.279 |
| Offshore | - | - | 0.30 (15.4) | 0.39 (15.4) | - | - | 0.31 |

AW (anzulegender Wert, ct/kWh) typical per cohort: onshore before 2016 = EEG 2009-2014 initial value incl.
system-service bonus (~8.9, most inland sites still in the extended initial period); 2016-20 mix of
administrative values 2016-18 (~8.2) and tenders 2017-20 (~6.2 incl. reference-yield correction); 2021-22
tenders (~5.9 x 1.07); 2023-25 tenders at the cap 7.35. Solar before 2016: EEG 2010-2014 ground-mounted and
large rooftop (9-28 ct; 12 is a conservative typical value); later cohorts mostly tenders (4.3-5.5 ground,
rooftop tenders higher). Offshore: base tariff 15.4 ct (Stauchungsmodell 19.4 ct for 8 years, then 15.4 in
the extension), commissioned before the WindSeeG tenders.

Resulting bids (EUR/MWh): January week: solar MP<2016 -8, onshore -16.6 / -2.2 / 0 / -0.2, offshore -73 / -28,
fixed-tariff PV -500 (before 25 Feb all at -500). June week: solar -500 / -150 / -100 / -17 / -6 / -0.4,
onshore -27 / -6 / 0 / -0.1, offshore -91 / -35.

### Grid variant

Same bids. Redispatch compensates the operator's lost revenue including the premium (§ 13a EnWG), so the
TSO's cost of curtailing a tranche is the same as its market bid. Small PV under the fixed tariff is
distribution-connected and outside Redispatch 2.0 (>= 100 kW); at -500 / -150 the grid run curtails it
only as the very last resort, which is what the TSO-only observed series implies. Overlap with WP4.5b
(agent `wp45`): a grid-only solar cost should be added on top of these marginal costs.

## Sources

- BMWK, Monitoring der Direktvermarktung, Jahresbericht 2024 (Table 1: MP 92.8 GW, other DV 23.5 GW,
  Ausfallvergütung 0.9 GW end 2024; Table 2 and ch. 3.4: negative hours, run lengths, bidding behaviour).
  https://www.bundeswirtschaftsministerium.de/Redaktion/DE/Publikationen/Energie/monitoring-der-direktvermarktung-jahresbericht-24.pdf
- Next Kraftwerke, Direktvermarktung (monthly MP capacity by source and MP vs other DV, from netztransparenz.de).
  https://www.next-kraftwerke.de/wissen/direktvermarktung
- EEV § 2, § 5 (price limits -200..-100 since 25 Feb 2025; before -350..-150 in exceptional cases).
  https://www.gesetze-im-internet.de/ausglmechv_2015/BJNR014610015.html ; https://www.buzer.de/gesetz/11489/v321774-2025-02-25.htm
- § 51 EEG (6 h EEG 2017, 4 h EEG 2021, 3 h EEG 2023 in 2024-26) and Solarspitzengesetz (every negative
  quarter-hour for plants since 25 Feb 2025).
- Monthly market values: netztransparenz.de as reported by pv magazine / Solarserver / DGS (Dec 2024 to
  Aug 2025).
- 2024 DE-LU day-ahead prices: Energy-Charts API (Bundesnetzagentur | SMARD.de, CC BY 4.0).

Left out (test-week rule): search results also showed the September 2025 market values (they contain the test
week). They are not used; the test week bids with the August 2025 values.

## Results (run 2026-12-11 13:20, worktree negbids; composed network rebuilt in the worktree, so small
differences to main's 6b are possible)

| Week | price MAE (bias) | negative hours model / obs | TSO curtailment MAE (model / obs GWh) | market-run curtailment |
|---|---|---|---|---|
| Jan, 6b | 17.1 (+4.3) | 0 / 0 | 33.7 (86 / 322) | 0 |
| Jan, 7a | 17.1 (+4.3) | 0 / 0 | 34.4 (81 / 322) | 0 |
| Jun, 6b | 20.0 (-13.3) | 0 / 32 | 18.9 (159 / 230) | 485 GWh |
| Jun, 7a | 19.9 (-13.4) | 11 / 32 | 24.0 (80 / 230) | 432 GWh |

- January: no negative hour (good out-of-sample check); scores unchanged.
- June: 11 negative hours, all inside observed negative hours, but only down to -2.8 EUR/MWh (obs mean -9.9,
  min -32.75). The surplus is absorbed by the shallowest tranches (MP 2023+ solar -2.8, onshore -0.9, 0-bid
  rest ~39 % of wind) plus exports to neighbours whose wind and solar still bid 0. Deeper prices would need
  the neighbours' subsidy bids too (not done) or deeper German bids (not justified by the rules).
- Curtailment: the grid run can no longer curtail fixed-tariff PV (-500/-150), so grid-run curtailment falls
  626 -> 486 GWh and the TSO metric halves (159 -> 80 GWh, MAE 18.9 -> 24.0). Physically intended (TSOs do not
  curtail small PV), but it shows the remaining TSO curtailment had been mostly solar.

Figures: negbids/price_hourly.png, negbids/price_duration.png, negbids/curtailment_hourly.png
(reference line = main's results at 5f, which scores like 6b within noise; script plot_negbids.py).
