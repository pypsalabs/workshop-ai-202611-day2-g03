"""Hourly 2m temperature of 2024 at 14 large German cities, population-weighted (proxy for heat demand).

Source: Open-Meteo historical weather API (ERA5 reanalysis, the same reanalysis as the model's cutout
europe-2025-sarah3-era5). Weather only, no market outcome. 2024 is the year before the backcast.
Writes workshop/notes/chp/temperature_de_2024.csv (UTC hour, t_de in degC).
Run: pixi run python workshop/notes/chp/fetch_temperature_2024.py
"""
import json
import urllib.request

import pandas as pd

# name: (lat, lon, population in millions, 2023)
CITIES = {
    "Berlin": (52.52, 13.40, 3.76), "Hamburg": (53.55, 9.99, 1.91), "Muenchen": (48.14, 11.58, 1.51),
    "Koeln": (50.94, 6.96, 1.08), "Frankfurt": (50.11, 8.68, 0.77), "Stuttgart": (48.78, 9.18, 0.63),
    "Duesseldorf": (51.23, 6.78, 0.63), "Leipzig": (51.34, 12.37, 0.62), "Dortmund": (51.51, 7.47, 0.60),
    "Essen": (51.46, 7.01, 0.59), "Bremen": (53.08, 8.80, 0.58), "Dresden": (51.05, 13.74, 0.57),
    "Hannover": (52.38, 9.73, 0.55), "Nuernberg": (49.45, 11.08, 0.53),
}

if __name__ == "__main__":
    lat = ",".join(str(v[0]) for v in CITIES.values())
    lon = ",".join(str(v[1]) for v in CITIES.values())
    url = ("https://archive-api.open-meteo.com/v1/archive?latitude=" + lat + "&longitude=" + lon +
           "&start_date=2024-01-01&end_date=2024-12-31&hourly=temperature_2m&timezone=GMT&models=era5")
    data = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pypsa-workshop"}),
                                            timeout=120))
    w = pd.Series({k: v[2] for k, v in CITIES.items()})
    t = pd.DataFrame({k: d["hourly"]["temperature_2m"] for k, d in zip(CITIES, data)},
                     index=pd.to_datetime(data[0]["hourly"]["time"]))
    out = (t * w).sum(axis=1) / w.sum()
    out.rename("t_de").rename_axis("utc").round(2).to_csv("workshop/notes/chp/temperature_de_2024.csv")
    print(out.describe().round(1))
