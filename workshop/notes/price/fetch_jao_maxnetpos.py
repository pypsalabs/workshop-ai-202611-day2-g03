"""Core flow-based max/min net positions of DE-LU, hourly, from the JAO Publication Tool.

Endpoint: publicationtool.jao.eu/core/api/data/maxNetPos. These are the extreme net positions of the
flow-based domain that is published *before* the day-ahead auction (trade limits), so they may be used
for any week incl. the test week (AGENTS.md). Do NOT add endpoints with auction results (net positions,
flows, prices) here: those are outcomes.

Writes data/backcast/jao/maxnetpos_de_<monday>.csv: UTC hour, min_de (MW, negative = import limit),
max_de (MW, export limit). Covers the two lead-in days before each Monday.
"""
import json, sys, time, urllib.request
import pandas as pd

WEEKS = sys.argv[1:] or ["2025-01-06", "2025-06-23", "2025-09-15", "2025-03-10"]
for monday in WEEKS:
    start = pd.Timestamp(monday) - pd.Timedelta(days=2)
    rows = []
    for day in pd.date_range(start, periods=9, freq="D"):
        url = ("https://publicationtool.jao.eu/core/api/data/maxNetPos?"
               f"FromUtc={day:%Y-%m-%dT%H:%M:%S}.000Z&ToUtc={day + pd.Timedelta(days=1):%Y-%m-%dT%H:%M:%S}.000Z")
        for attempt in range(5):
            try:
                d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pypsa-workshop"}), timeout=60))
                break
            except Exception:
                time.sleep(10)
        rows += [{"utc": r["dateTimeUtc"], "min_de": r["minDE"], "max_de": r["maxDE"]} for r in d["data"]]
        time.sleep(1)
    df = pd.DataFrame(rows).drop_duplicates("utc")
    df["utc"] = pd.to_datetime(df.utc).dt.tz_localize(None)
    # 15-min MTUs from Oct 2025 onwards; hourly mean keeps every week on the model's hourly grid
    df = df.set_index("utc").resample("1h").mean()
    df.to_csv(f"data/backcast/jao/maxnetpos_de_{monday}.csv")
    print(monday, len(df), df.describe().loc[["min", "mean", "max"]].round(0).to_dict())
