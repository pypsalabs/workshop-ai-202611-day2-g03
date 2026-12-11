"""What step 6c (unit commitment of German lignite, coal, CCGT) changes against step 6b, both training weeks.

Row 1: day-ahead price DE-LU, observed vs 6b vs 6c.
Row 2: German lignite output, measured (Energy-Charts, training weeks only) vs 6b vs 6c.
Row 3: change 6c minus 6b in German generation by group and in German net import, market run.

Series are extracted once from the solved networks into series_<week>.csv next to this file; later runs plot
from the CSVs. Run: pixi run python workshop/notes/steps/6c-unit-commitment/plot_6c.py [--base6b DIR] [--run6c DIR]
"""

import argparse
import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

HERE = Path(__file__).parent
WEEKS = {"2025-01-06": "6 to 12 January", "2025-06-23": "23 to 29 June"}
GROUPS = ["Lignite", "Coal", "Gas"]

ap = argparse.ArgumentParser()
ap.add_argument("--base6b", default="/tmp/s6b/weeks", help="weeks/ folder of the step 6b run")
ap.add_argument("--run6c", default=str(ROOT / "results/de-backcast-2025-nordic/backcast/weeks"))
args = ap.parse_args()


def german_series(weeks_dir: Path, week: str) -> pd.DataFrame:
    import pypsa

    n = pypsa.Network(weeks_dir / week / "solved_market.nc")
    p = pd.read_csv(weeks_dir / week / "predictions.csv", parse_dates=["time_utc"], index_col="time_utc")
    de = n.buses.index[n.buses.country == "DE"]
    g = n.generators[n.generators.bus.isin(de) & (n.generators.carrier != "load shedding")]
    gen = n.generators_t.p[g.index].T.groupby(g.carrier.map(st.group)).sum().T
    s = n.storage_units[n.storage_units.bus.isin(de)]
    sto = n.storage_units_t.p[s.index].sum(axis=1)
    load = n.loads_t.p_set[n.loads.index[n.loads.bus.isin(de)]].sum(axis=1)
    out = gen.reindex(columns=GROUPS, fill_value=0.0)
    out["net import"] = load - gen.sum(axis=1) - sto
    out["price"] = p.price_model
    return out.loc[p.index]  # MW, price in EUR/MWh


data = {}
for week in WEEKS:
    f = HERE / f"series_{week}.csv"
    if not f.exists():
        b = german_series(Path(args.base6b), week).add_suffix(" 6b")
        c = german_series(Path(args.run6c), week).add_suffix(" 6c")
        p = pd.read_csv(Path(args.run6c) / week / "predictions.csv", parse_dates=["time_utc"], index_col="time_utc")
        a = pd.read_csv(ROOT / f"workshop/notes/price/actual_{week}.csv", index_col=0, parse_dates=True)
        m = pd.concat([b, c], axis=1)
        m["price observed"] = p.price_observed
        m["Lignite measured"] = a["Fossil brown coal / lignite"].reindex(m.index)
        m.rename_axis("time_utc").to_csv(f)
    data[week] = pd.read_csv(f, index_col=0, parse_dates=True)

st.use()
fig, axes = plt.subplots(3, 2, figsize=(11, 8.2), sharex="col", height_ratios=[1, 0.9, 0.9])
for j, (week, name) in enumerate(WEEKS.items()):
    d = data[week]

    ax = axes[0, j]
    ax.plot(d.index, d["price observed"], color=st.TEXT, lw=1.1)
    ax.plot(d.index, d["price 6b"], color=st.NEUTRAL, lw=1.6)
    ax.plot(d.index, d["price 6c"], color=st.BLUE, lw=1.0)
    ax.set_title(f"{name} 2025: day-ahead price DE-LU, EUR/MWh", loc="left")
    mae = {k: (d[f"price {k}"] - d["price observed"]).abs().mean() for k in ("6b", "6c")}
    ax.text(0.01, 0.97, f"MAE {mae['6b']:.1f} (6b)  |  {mae['6c']:.1f} (6c)", transform=ax.transAxes, va="top",
            fontsize=7.5, color=st.TEXT)
    st.legend_squares(ax, [(st.TEXT, "observed"), (st.NEUTRAL, "6b"), (st.BLUE, "6c unit commitment")],
                      loc="upper right")
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo, hi + 0.22 * (hi - lo))

    ax = axes[1, j]
    ax.plot(d.index, d["Lignite measured"] / 1e3, color=st.TEXT, lw=1.1)
    ax.plot(d.index, d["Lignite 6b"] / 1e3, color=st.NEUTRAL, lw=1.6)
    ax.plot(d.index, d["Lignite 6c"] / 1e3, color=st.BLUE, lw=1.0)
    ax.set_title("Lignite in Germany, GW (market run; measured: Energy-Charts)", loc="left")
    ax.set_ylim(0, 16)

    ax = axes[2, j]
    ax.axhline(0, color=st.FAINT, lw=0.6)
    colors = {"Lignite": st.GROUPS["Lignite"], "Coal": st.GROUPS["Coal"], "Gas": st.GROUPS["Gas"],
              "net import": st.VERMILLION}
    for k, c in colors.items():
        ax.plot(d.index, (d[f"{k} 6c"] - d[f"{k} 6b"]) / 1e3, color=c, lw=1.0)
    ax.set_title("Change 6c minus 6b in Germany, GW", loc="left")
    ax.xaxis.set_major_locator(mdates.DayLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
    if j == 1:
        st.legend_squares(ax, [(c, k) for k, c in colors.items()], loc="upper left", bbox_to_anchor=(1.01, 1),
                          fontsize=7.5)

fig.suptitle("Step 6c: linearised unit commitment of German lignite, coal and CCGT, against step 6b",
             x=0.01, ha="left", fontweight="bold")
out = HERE / "compare_6b_6c.png"
fig.savefig(out, dpi=300)
print(out)
