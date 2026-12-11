"""Overview of the current model state on both training weeks.

Row 1: hourly day-ahead price, model (market run) vs observed.
Row 2: daily TSO curtailment, model (grid minus market run) vs observed.
Row 3: German generation in the market run, by technology group.

Run: pixi run python workshop/notes/plot_status.py [--run RUN] [--title TITLE]
  default run de-backcast-2025-nordic (the reference model since 2026-12-11) -> status.png;
  another run, e.g. de-backcast-2025 (old reference) -> status_de-backcast-2025.png.
The previous plot is kept in workshop/notes/status_history/ before it is overwritten.
"""

import argparse
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import pypsa

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

REFERENCE = "de-backcast-2025-nordic"
ap = argparse.ArgumentParser()
ap.add_argument("--run", default=REFERENCE, help="run name in results/")
ap.add_argument("--title", default="WP1 + WP2 + NO/SE with water value", help="what the state contains")
args = ap.parse_args()

RES = ROOT / f"results/{args.run}/backcast"
WEEKS = {"2025-01-06": "6 to 12 January", "2025-06-23": "23 to 29 June"}
suffix = "" if args.run == REFERENCE else "_" + args.run
OUT = ROOT / f"workshop/notes/status{suffix}.png"

st.use()
metrics = pd.read_csv(RES / "metrics_summary.csv", index_col="week")
fig, axes = plt.subplots(3, 2, figsize=(11, 8.2), sharex="col", height_ratios=[1, 0.8, 1.2])

for j, (week, name) in enumerate(WEEKS.items()):
    p = pd.read_csv(RES / f"weeks/{week}/predictions.csv", parse_dates=["time_utc"], index_col="time_utc")
    m = metrics.loc[week]

    # price
    ax = axes[0, j]
    ax.plot(p.index, p.price_observed, color=st.TEXT, lw=1.2)
    ax.plot(p.index, p.price_model, color=st.BLUE, lw=1.2)
    ax.axhline(0, color=st.FAINT, lw=0.6)
    ax.set_title(f"{name} 2025: day-ahead price DE-LU, EUR/MWh", loc="left")
    ax.text(0.01, 0.97, f"MAE {m.price_mae:.1f}  |  bias {m.price_bias:+.1f}  |  "
            f"negative hours {m.negative_price_hours_model:.0f} model / {m.negative_price_hours_observed:.0f} observed",
            transform=ax.transAxes, va="top", fontsize=7.5, color=st.TEXT)
    st.legend_squares(ax, [(st.TEXT, "observed"), (st.BLUE, "model")], loc="upper right")
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo, hi + 0.22 * (hi - lo))  # room for the score line

    # daily curtailment, days in local time as in compute_metrics.py
    ax = axes[1, j]
    day = pd.to_datetime(p.time_local).dt.normalize().values
    d = p[["curtailment_observed", "curtailment_model"]].groupby(day).sum() / 1e3
    x = d.index + pd.Timedelta(hours=11)  # noon local = 11:00 UTC (winter); close enough for the bar position
    w = pd.Timedelta(hours=8)
    ax.bar(x - w / 2, d.curtailment_observed, width=w, color=st.TEXT, linewidth=0, zorder=2)
    ax.bar(x + w / 2, d.curtailment_model, width=w, color=st.BLUE, linewidth=0, zorder=2)
    ax.set_title("TSO curtailment of wind and solar, GWh per day", loc="left")
    ax.text(0.01, 0.97, f"daily MAE {m.curtailment_daily_mae_gwh:.1f}  |  week total "
            f"{m.curtailment_model_gwh:.0f} model / {m.curtailment_observed_gwh:.0f} observed GWh",
            transform=ax.transAxes, va="top", fontsize=7.5, color=st.TEXT)
    ax.set_ylim(0, max(d.max().max() * 1.25, 1))

    # German generation, market run
    n = pypsa.Network(RES / f"weeks/{week}/solved_market.nc")
    de = n.buses.index[n.buses.country == "DE"]
    g = n.generators[n.generators.bus.isin(de) & (n.generators.carrier != "load shedding")]
    gen = n.generators_t.p[g.index].T.groupby(g.carrier).sum().T
    s = n.storage_units[n.storage_units.bus.isin(de)]
    sto = n.storage_units_t.p[s.index].T.groupby(s.carrier).sum().T.clip(lower=0)
    mix = st.by_group(pd.concat([gen, sto], axis=1).T).T.loc[p.index] / 1e3
    load = n.loads_t.p_set[n.loads.index[n.loads.bus.isin(de)]].sum(axis=1).loc[p.index] / 1e3
    ax = axes[2, j]
    ax.stackplot(mix.index, mix.T.values, colors=[st.GROUPS[c] for c in mix.columns], linewidth=0)
    ax.plot(load.index, load, color=st.TEXT, lw=1.0, ls="--")
    ax.set_title("Generation in Germany, model (market run), GW", loc="left")
    ax.xaxis.set_major_locator(mdates.DayLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
    if j == 1:
        st.legend_squares(ax, [(st.GROUPS[c], c) for c in mix.columns[::-1]] + [(st.TEXT, "load (dashed)")],
                          loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=7.5)

fig.suptitle(f"Backcast Germany 2025, {args.run}: {args.title}", x=0.01, ha="left",
             fontweight="bold")
if OUT.exists():  # keep the previous plot as an intermediate
    HIST = OUT.parent / "status_history"
    HIST.mkdir(exist_ok=True)
    rev = subprocess.run(["git", "log", "-1", "--format=%h", "--", str(OUT)], cwd=ROOT,
                         capture_output=True, text=True).stdout.strip() or "untracked"
    keep = HIST / f"{OUT.stem}_{datetime.now():%Y-%m-%d_%H%M}_{rev}.png"
    shutil.copy2(OUT, keep)
    print("previous plot kept as", keep)
fig.savefig(OUT, dpi=300)
print(OUT)
