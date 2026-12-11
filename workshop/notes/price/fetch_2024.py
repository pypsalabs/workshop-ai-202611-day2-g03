"""German generation by type, hourly, for 2024 (the year before the backcast; no test-week information).

Source: Energy-Charts public_power (Fraunhofer ISE; ENTSO-E / SMARD, CC BY 4.0).
Used to derive year-round thermal availability and must-run floors for WP3.
Writes workshop/notes/price/actual_de_2024.csv (UTC, MW).
"""
import json, urllib.request, urllib.error
import pandas as pd

parts = []
import time
for m in range(1, 13):
    time.sleep(8)
    start = f"2024-{m:02d}-01"; end = (pd.Timestamp(start) + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")
    url = f"https://api.energy-charts.info/public_power?country=de&start={start}&end={end}"
    for attempt in range(5):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pypsa-workshop"}), timeout=120)); break
        except urllib.error.HTTPError:
            time.sleep(30)
    idx = pd.to_datetime(d["unix_seconds"], unit="s", utc=True)
    parts.append(pd.DataFrame({p["name"]: p["data"] for p in d["production_types"]}, index=idx).astype(float))
df = pd.concat(parts); df = df[~df.index.duplicated()].resample("1h").mean()
df.index = df.index.tz_localize(None)
df = df.loc["2024"]
df.to_csv("workshop/notes/price/actual_de_2024.csv")
print(df.shape, df.index[0], df.index[-1])
