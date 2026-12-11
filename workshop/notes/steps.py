"""Keep and compare intermediate calibration steps.

  pixi run python workshop/notes/steps.py save <name> "<what changed>"
      copies metrics_summary.csv, predictions.csv per week and German wind/solar availability
      (market run) of the current results into workshop/notes/steps/<name>/
  pixi run python workshop/notes/steps.py plot [name ...]
      draws baseline + the named steps (default: all, in order of creation) into
      workshop/notes/steps/compare.png: hourly price, daily curtailment, scores per step

The baseline is workshop/backcast-baseline/ (calibrate() empty).
"""

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

RES = ROOT / "results/de-backcast-2025/backcast"
BASE = ROOT / "workshop/backcast-baseline"
STEPS = ROOT / "workshop/notes/steps"
WEEKS = {"2025-01-06": "6 to 12 January", "2025-06-23": "23 to 29 June"}


def save(name: str, note: str) -> None:
    import pypsa

    out = STEPS / name
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy(RES / "metrics_summary.csv", out / "metrics_summary.csv")
    for week in WEEKS:
        (out / week).mkdir(exist_ok=True)
        shutil.copy(RES / f"weeks/{week}/predictions.csv", out / week / "predictions.csv")
        n = pypsa.Network(RES / f"weeks/{week}/solved_market.nc")
        g = n.generators[(n.generators.bus.map(n.buses.country) == "DE")
                         & n.generators.carrier.isin(["onwind", "offwind-ac", "offwind-dc", "offwind-float", "solar"])]
        avail = (n.generators_t.p_max_pu[g.index] * g.p_nom).T.groupby(g.carrier.str.split("-").str[0]).sum().T
        avail.round(1).to_csv(out / week / "available_de_mw.csv")
    meta = {"name": name, "note": note, "saved": datetime.now().isoformat(timespec="minutes")}
    (out / "step.json").write_text(json.dumps(meta, indent=1))
    print(f"saved {out}")


def load(path: Path, week: str) -> pd.DataFrame:
    return pd.read_csv(path / week / "predictions.csv", parse_dates=["time_utc"], index_col="time_utc")


def plot(names: list[str]) -> None:
    st.use()
    if not names:
        steps = sorted((p for p in STEPS.glob("*/step.json")), key=lambda p: json.loads(p.read_text())["saved"])
        names = [p.parent.name for p in steps]
    runs = [("baseline", BASE)] + [(nm, STEPS / nm) for nm in names]
    # grey ramp for earlier steps, blue for the latest one
    greys = ["#c4c4c4", "#9a9a9a", "#707070", "#4d4d4d"]
    colors = [greys[min(i, len(greys) - 1)] for i in range(len(runs) - 1)] + [st.BLUE]
    metrics = {nm: pd.read_csv(p / "metrics_summary.csv", index_col="week") for nm, p in runs}

    fig, axes = plt.subplots(3, 2, figsize=(11.5, 8.6), height_ratios=[1.1, 0.8, 0.8])
    for j, (week, title) in enumerate(WEEKS.items()):
        obs = load(BASE, week)
        ax = axes[0, j]
        ax.plot(obs.index, obs.price_observed, color=st.TEXT, lw=1.3)
        for (nm, p), c in zip(runs, colors):
            ax.plot(obs.index, load(p, week).price_model, color=c, lw=1.1 if c != st.BLUE else 1.5)
        ax.axhline(0, color=st.FAINT, lw=0.6)
        ax.set_title(f"{title} 2025: day-ahead price DE-LU, EUR/MWh", loc="left")
        ax.xaxis.set_major_locator(mdates.DayLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))

        ax = axes[1, j]
        day = pd.to_datetime(obs.time_local).dt.normalize().values
        daily = {"observed": obs.curtailment_observed.groupby(day).sum() / 1e3}
        for nm, p in runs:
            daily[nm] = load(p, week).curtailment_model.groupby(day).sum() / 1e3
        d = pd.DataFrame(daily)
        x = np.arange(len(d))
        w = 0.8 / d.shape[1]
        for k, (col, c) in enumerate(zip(d.columns, [st.TEXT] + colors)):
            ax.bar(x - 0.4 + (k + 0.5) * w, d[col], w, color=c, linewidth=0)
        ax.set_xticks(x, [pd.Timestamp(t).strftime("%a %d") for t in d.index])
        ax.set_title("TSO curtailment of wind and solar, GWh per day", loc="left")

        ax = axes[2, j]
        mae_p = [metrics[nm].loc[week, "price_mae"] for nm, _ in runs]
        mae_c = [metrics[nm].loc[week, "curtailment_daily_mae_gwh"] for nm, _ in runs]
        xx = np.arange(len(runs))
        ax.bar(xx - 0.2, mae_p, 0.38, color=colors, linewidth=0)
        ax.bar(xx + 0.2, mae_c, 0.38, color=colors, linewidth=0, alpha=st.TINT)
        for i in range(len(runs)):
            ax.text(xx[i] - 0.2, mae_p[i], f"{mae_p[i]:.1f}", ha="center", va="bottom", fontsize=7.5, color=st.TEXT)
            ax.text(xx[i] + 0.2, mae_c[i], f"{mae_c[i]:.1f}", ha="center", va="bottom", fontsize=7.5, color=st.TEXT)
        ax.set_xticks(xx, [nm for nm, _ in runs], fontsize=7.5)
        ax.set_title("Scores: price MAE, EUR/MWh (solid) | curtailment MAE, GWh/day (light)", loc="left")

    st.legend_squares(axes[0, 1], [(st.TEXT, "observed")] + [(c, nm) for (nm, _), c in zip(runs, colors)],
                      loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=7.5)
    fig.suptitle("Calibration steps against observed, training weeks", x=0.01, ha="left", fontweight="bold")
    fig.savefig(STEPS / "compare.png", dpi=200)
    print(STEPS / "compare.png")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "save":
        save(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
    else:
        plot(sys.argv[2:])
