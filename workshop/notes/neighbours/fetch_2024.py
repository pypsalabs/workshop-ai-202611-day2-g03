"""Fetch 2024 data (the year before; no 2025 outcomes) from Energy-Charts (Fraunhofer ISE, CC BY 4.0).

1. Scheduled commercial exchange of Germany per neighbour (`/cbet`, GW, positive = import into DE),
   -> cbet_de_2024.csv, hourly mean, UTC.
2. Nuclear output of the neighbours with nuclear plants (`/public_power`),
   -> nuclear_2024.csv, hourly mean MW, UTC.

Usage: pixi run python workshop/notes/exchange/fetch_2024.py
"""
import json
import time
import urllib.request
from pathlib import Path

import pandas as pd

OUT = Path(__file__).parent
API = "https://api.energy-charts.info"
MONTHS = pd.date_range("2024-01-01", "2025-01-01", freq="MS")


def get(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "pypsa-workshop"})
            return json.load(urllib.request.urlopen(req, timeout=120))
        except Exception as e:  # noqa: BLE001
            print("retry", url, e)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(url)


def monthly(path_fmt):
    for start, end in zip(MONTHS[:-1], MONTHS[1:]):
        assert start.year == 2024
        yield get(API + path_fmt.format(start=start.date(), end=(end - pd.Timedelta("1D")).date()))


def to_frame(d, entries, key="name"):
    idx = pd.to_datetime(d["unix_seconds"], unit="s", utc=True).tz_localize(None)
    return pd.DataFrame({e[key]: e["data"] for e in entries}, index=idx).astype(float)


cbet = pd.concat(to_frame(d, d["countries"]) for d in monthly("/cbet?country=de&start={start}&end={end}"))
cbet = cbet[~cbet.index.duplicated()].resample("1h").mean()
cbet.to_csv(OUT / "cbet_de_2024.csv")
print("cbet", cbet.shape, cbet.columns.tolist())

nuc = {}
for cc in ["fr", "be", "ch", "cz", "nl"]:
    parts = []
    for d in monthly(f"/public_power?country={cc}" + "&start={start}&end={end}"):
        df = to_frame(d, d["production_types"])
        parts.append(df.get("Nuclear", pd.Series(index=df.index, dtype=float)))
    s = pd.concat(parts)
    nuc[cc.upper()] = s[~s.index.duplicated()].resample("1h").mean()
    print(cc, len(nuc[cc.upper()]), nuc[cc.upper()].describe().round(0).to_dict())
pd.DataFrame(nuc).to_csv(OUT / "nuclear_2024.csv")
