"""Daily population-weighted German temperature of 2025 from the model's own weather (cutout), same 14 cities
as fetch_temperature_2024.py. Weather only (already in the model for every week, AGENTS.md).
Writes data/backcast/temperature_de_2025.csv (UTC day, t_de in degC), read by calibrate() (step 6b).
Run: pixi run python workshop/notes/chp/temperature_2025_from_cutout.py
"""
import sys
from pathlib import Path

import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).parent))
from fetch_temperature_2024 import CITIES  # noqa: E402

CUTOUT = "/data/europe/raw/data/cutout/archive/v1.0/europe-2025-sarah3-era5.nc"
ds = xr.open_dataset(CUTOUT)["temperature"]
w = pd.Series({k: v[2] for k, v in CITIES.items()})
t = pd.DataFrame({k: ds.sel(x=v[1], y=v[0], method="nearest").to_series() for k, v in CITIES.items()})
if t.mean().mean() > 200:  # Kelvin
    t = t - 273.15
hourly = (t * w).sum(axis=1) / w.sum()
hourly.rename("t_de").rename_axis("utc").round(2).to_csv(Path(__file__).parent / "temperature_de_2025_hourly.csv")
daily = hourly.resample("D").mean()
daily.rename("t_de").rename_axis("utc").round(2).to_csv("data/backcast/temperature_de_2025.csv")
print(daily.describe().round(1))
