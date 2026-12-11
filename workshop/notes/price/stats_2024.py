"""Thermal availability and monthly must-run floors of German plants, from 2024 hourly output.

Data: workshop/notes/price/actual_de_2024.csv (fetch_2024.py, Energy-Charts public net generation) and
installed capacity, mean of end-2023 and end-2024 (Energy-Charts installed_power, yearly).
2024 is the year before the backcast, so nothing here contains test-week information.

availability = max of output / installed (at that time) in the 50 hours of highest residual load of 2024.
    These are the Nov/Dec Dunkelflaute hours (prices up to ~900 EUR/MWh), when every plant that was
    on the market ran. What is left over is grid reserve, outages, and industrial plants that serve
    their own site (not in the public load the model uses).
floor(month) = 5th percentile of hourly output in that month / installed: output that ran regardless
    of price (heat-led CHP, industrial, inflexible units, EEG biomass).
Run: pixi run python workshop/notes/price/stats_2024.py
"""
import pandas as pd

a = pd.read_csv("workshop/notes/price/actual_de_2024.csv", index_col=0, parse_dates=True)
INSTALLED_GW = {"lignite": (18.362, 15.174), "coal": (18.257, 15.389), "gas": (35.729, 35.677),
                "oil": (4.315, 3.713), "biomass": (8.842, 8.936)}
COLS = {"lignite": "Fossil brown coal / lignite", "coal": "Fossil hard coal", "gas": "Fossil gas",
        "oil": "Fossil oil", "biomass": "Biomass"}
top = a["Residual load"].nlargest(50).index
avail, floor = {}, {}
# Installed capacity at the time of each hour (step 6d fix, u06): the big lignite closures of 2024 came on
# 31 March, so January-March is divided by end-2023 capacity and April-December by end-2024. The first version
# divided every hour by the mean of both, so the January 2024 output (with 18.4 GW still installed) gave a
# lignite availability of 0.946, more than ran in any hour after the closures (0.90).
SPRING = pd.Timestamp("2024-04-01")
for k, c in COLS.items():
    cap = pd.Series(INSTALLED_GW[k][1], index=a.index).where(a.index >= SPRING, INSTALLED_GW[k][0]) * 1e3
    share = a[c] / cap
    avail[k] = share.loc[top].max()
    floor[k] = share.groupby(a.index.month).quantile(0.05)
print("availability:", pd.Series(avail).round(3).to_dict())
print("monthly floor:")
print(pd.DataFrame(floor).round(3).to_string())
