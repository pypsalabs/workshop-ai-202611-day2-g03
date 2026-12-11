"""Measured German wind and solar output of 2025, hourly, September left out.

Source: Energy-Charts public_power (Fraunhofer ISE; ENTSO-E / SMARD data, CC BY 4.0)
and installed_power (monthly). Output is *after* curtailment.

September (which contains the test week 15-21 Sep) is never requested and is
dropped again as a safeguard, per the workshop rule in AGENTS.md.

Run: pixi run python workshop/notes/wind/build_measured.py [cache_dir]
Writes workshop/notes/wind/measured_de_2025.csv (UTC, MW) and installed_de_2025.csv (GW).
"""

import json
import sys
import urllib.request
from pathlib import Path

import pandas as pd

OUT = Path(__file__).parent
CACHE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/ec_raw")
API = "https://api.energy-charts.info"
CHUNKS = [("2025-01-01", "2025-03-01"), ("2025-03-01", "2025-05-01"), ("2025-05-01", "2025-07-01"),
          ("2025-07-01", "2025-09-01"), ("2025-10-01", "2025-12-01"), ("2025-12-01", "2026-01-01")]
KEEP = {"Wind onshore": "onwind", "Wind offshore": "offwind", "Solar": "solar"}


def get(url: str, path: Path) -> dict:
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=300) as r:
            path.write_bytes(r.read())
    return json.loads(path.read_text())


frames = []
for a, b in CHUNKS:
    d = get(f"{API}/public_power?country=de&start={a}T00:00Z&end={b}T00:00Z", CACHE / f"pp_{a}.json")
    idx = pd.to_datetime(d["unix_seconds"], unit="s", utc=True)
    frames.append(pd.DataFrame({KEEP[p["name"]]: p["data"] for p in d["production_types"] if p["name"] in KEEP},
                               index=idx))
q = pd.concat(frames)
q = q[~q.index.duplicated()].astype(float)
q = q[(q.index.year == 2025) & (q.index.month != 9)]  # safeguard: no September at all
h = q.resample("h").mean().dropna(how="all")
h = h[h.index.month != 9]
h.index = h.index.tz_convert(None).rename("time_utc")
h.round(1).to_csv(OUT / "measured_de_2025.csv")

d = get(f"{API}/installed_power?country=de&time_step=monthly&installation_decommission=false", CACHE / "inst.json")
inst = pd.DataFrame({p["name"]: p["data"] for p in d["production_types"]}, index=pd.Index(d["time"], name="month"))
inst = inst[inst.index.str.endswith("2025") | (inst.index == "12.2024")]
inst = inst.rename(columns={"Wind onshore": "onwind", "Wind offshore": "offwind"})[["onwind", "offwind"]]
inst.to_csv(OUT / "installed_de_2025.csv")
print(h.describe().round(0), inst, sep="\n")
