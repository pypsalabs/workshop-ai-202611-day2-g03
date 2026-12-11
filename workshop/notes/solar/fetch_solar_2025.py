"""Measured German solar (and wind) public net generation and DE-LU day-ahead price of 2025, hourly, WITHOUT
September (the test week 15-21 Sep and any aggregate including it must not be used, AGENTS.md).

Source: Energy-Charts API (Fraunhofer ISE; ENTSO-E / SMARD, CC BY 4.0). Used for step 6h (solar availability
check), like workshop/notes/price/fetch_actual.py.
Writes workshop/notes/solar/actual_de_2025_no_sep.csv (UTC hour; MW; EUR/MWh).
Run: pixi run python workshop/notes/solar/fetch_solar_2025.py
"""
import json
import time
import urllib.request

import pandas as pd

MONTHS = [m for m in range(1, 13) if m != 9]  # never September
UA = {"User-Agent": "pypsa-workshop"}


def get(url):
    for attempt in range(5):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120))
        except Exception:
            time.sleep(10)
    raise RuntimeError(url)


frames = []
for m in MONTHS:
    start = pd.Timestamp(2025, m, 1)
    end = start + pd.offsets.MonthEnd(0)
    assert start.month != 9 and end.month != 9
    d = get(f"https://api.energy-charts.info/public_power?country=de&start={start:%Y-%m-%d}&end={end:%Y-%m-%d}")
    idx = pd.to_datetime(d["unix_seconds"], unit="s", utc=True)
    keep = {"Solar", "Wind onshore", "Wind offshore", "Load"}
    df = pd.DataFrame({p["name"]: p["data"] for p in d["production_types"] if p["name"] in keep}, index=idx)
    pr = get(f"https://api.energy-charts.info/price?bzn=DE-LU&start={start:%Y-%m-%d}&end={end:%Y-%m-%d}")
    price = pd.Series(pr["price"], index=pd.to_datetime(pr["unix_seconds"], unit="s", utc=True), name="price")
    df = df.astype(float).resample("1h").mean().join(price.astype(float).resample("1h").mean())
    frames.append(df)
    time.sleep(1)
out = pd.concat(frames)
out.index = out.index.tz_localize(None)
out = out[out.index.month != 9]  # month edges in UTC: drop any September hour
assert not (out.index.month == 9).any()
out.rename_axis("utc").round(1).to_csv("workshop/notes/solar/actual_de_2025_no_sep.csv")
print(out.resample("ME").sum().div(1e6).round(2)[["Solar"]].T)
