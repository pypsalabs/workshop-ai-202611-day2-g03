"""Write the model time series of every solved week in the hand-in format.

Same format as `rule backcast_test` (rules/backcast.smk): 168 hours, UTC, columns
`price_eur_mwh` and `curtailment_mw` (TSO curtailment = grid run minus market run).
Usage: pixi run python workshop/submission/export_weeks.py [run_name]
"""

import sys
from pathlib import Path

import pandas as pd

run = sys.argv[1] if len(sys.argv) > 1 else "de-backcast-2025-nordic"
root = Path(__file__).resolve().parents[2]
weeks_dir = root / "results" / run / "backcast" / "weeks"
out_dir = Path(__file__).resolve().parent

for week in ["2025-01-06", "2025-06-23", "2025-09-15"]:
    df = pd.read_csv(weeks_dir / week / "predictions.csv", index_col="time_utc")
    df = df[["price_model", "curtailment_model"]].rename(
        columns={"price_model": "price_eur_mwh", "curtailment_model": "curtailment_mw"}
    )
    if len(df) != 168 or df.isna().any().any():
        raise ValueError(f"{week}: expected 168 complete hours, got {len(df)} rows.")
    df.to_csv(out_dir / f"{week}.csv")
    print(week, f"mean price {df.price_eur_mwh.mean():.1f}", f"curtailment {df.curtailment_mw.sum() / 1e3:.0f} GWh")
