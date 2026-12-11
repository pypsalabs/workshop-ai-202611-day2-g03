# Nordic variant (config/config.nordic.yaml)

Run name `de-backcast-2025-nordic`: Norway and Sweden modelled (3 nodes each), Germany still 100
nodes. Interconnectors as built: NordLink DE-NO 1.4 GW, Baltic Cable DE-SE 0.6 GW, Skagerrak DK-NO
1.64 GW, NorNed NL-NO 0.7 GW, SwePol PL-SE 0.6 GW, DK-SE 2.5 GW AC + 0.68 GW DC.

    pixi run snakemake backcast_all -c2 --configfile config/config.backcast.yaml config/config.nordic.yaml
    pixi run python workshop/notes/plot_status.py --run de-backcast-2025-nordic --title "..."

`dayahead_daily_no2_se4.csv`: daily mean day-ahead prices of NO2 and SE4, 25 Nov 2024 to 12 Sep 2025,
Bundesnetzagentur | SMARD.de via api.energy-charts.info (CC BY 4.0). Cut at 12 Sep 2025 on purpose: the
water value of a week uses the 28 days before its first solved day, which for the test week is
16 Aug to 12 Sep. No data of the test week (15-21 Sep 2025). SE2 would fit the northern reservoirs
better, but Energy-Charts serves it under a licence that forbids external use, so SE4 is used.

Used by `nordic_water_value()` in workshop/calibration.py.
