"""Actual German generation by type and net imports for the two TRAINING weeks only.

Source: Energy-Charts API (Fraunhofer ISE; ENTSO-E / SMARD, CC BY 4.0). Used as a diagnostic of which
carriers the model dispatches wrongly, not as a fit target. September is never requested (AGENTS.md).
Writes workshop/notes/price/actual_<monday>.csv (UTC, hourly mean MW).
"""
import json, urllib.request
import pandas as pd

WEEKS = {"2025-01-06": ("2025-01-04", "2025-01-13"), "2025-06-23": ("2025-06-21", "2025-06-30")}
for monday, (start, end) in WEEKS.items():
    assert not start.startswith("2025-09") and not end.startswith("2025-09")
    url = f"https://api.energy-charts.info/public_power?country=de&start={start}&end={end}"
    d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pypsa-workshop"}), timeout=60))
    idx = pd.to_datetime(d["unix_seconds"], unit="s", utc=True)
    df = pd.DataFrame({p["name"]: p["data"] for p in d["production_types"]}, index=idx).astype(float)
    df = df.resample("1h").mean()
    df.index = df.index.tz_localize(None)
    df.to_csv(f"workshop/notes/price/actual_{monday}.csv")
    print(monday, df.columns.tolist())
