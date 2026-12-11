"""Step 2 of WP1: fit a transfer curve model capacity factor -> available capacity factor.

Target: the duration curve of *available* German wind in 2025 (September left out) =
measured output plus the energy curtailed for congestion. Measured output is after
curtailment; adding it back lets the grid run still curtail. Curtailed shares from
Bundesnetzagentur/SMARD, Netzengpassmanagement 2024 (last full year before 2025):
offshore 4,562 GWh, onshore 3,384 GWh. Curtailment is assumed to grow linearly with the
output level, s(y) = k * y / max(y), k set so the curtailed energy share matches.

Fit: each generator's hourly p_max_pu x is mapped through a smooth curve: onshore with three
parameters, y = ymax * (1 - exp(-(x / c) ** p)); offshore with two, y = ymax * tanh(a x / ymax)
(constant derate at low wind, smooth cap at high wind; freer offshore shapes used their freedom to
jump at the model's plateau of 0.8855, where 15 % of hours are tied). The parameters minimise the distance between the sorted German
aggregate after the mapping (per generator, weighted by p_nom) and the sorted target. Applying it per
generator and fitting on the aggregate accounts for nodes swinging more than the national average.
Few parameters instead of free knots: no steps and less room to fit noise.

Offshore uses the capacity already moved to the real farm clusters (offshore_clusters_de.csv).
Prints the table for workshop/calibration.py and writes fit_wind.png.
Run: pixi run python workshop/notes/wind/fit_wind.py  (after build_measured.py and diag_wind.py)
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

HERE = ROOT / "workshop/notes/wind"
st.use()

# share of available energy curtailed for congestion in 2024 (SMARD/BNetzA; production 2024 approx.)
CURTAILED = {"onwind": 3.38 / (111 + 3.38), "offwind": 4.56 / (25.7 + 4.56)}
# onwind: y = ymax * (1 - exp(-(x / c) ** p)), x = model p_max_pu of one generator
# offwind: y = ymax * tanh(a * x / ymax) (the model's offshore profile tops out at 0.8855)
X0 = {"onwind": (0.75, 0.45, 1.2)}

# --- data -----------------------------------------------------------------------------------------
model = pd.read_csv(HERE / "model_cf_2025.csv", parse_dates=["time_utc"], index_col="time_utc")
meas = pd.read_csv(HERE / "measured_de_2025.csv", parse_dates=["time_utc"], index_col="time_utc")
inst = pd.read_csv(HERE / "installed_de_2025.csv", index_col="month", dtype={"month": str})
inst.index = pd.to_datetime(inst.index, format="%m.%Y") + pd.offsets.MonthEnd(0) + pd.Timedelta(hours=23)
inst = inst.reindex(inst.index.union(meas.index)).interpolate("time").reindex(meas.index)
mcf = pd.DataFrame({"onwind": meas.onwind / inst.onwind / 1e3, "offwind": meas.offwind / inst.offwind / 1e3})
hours = mcf.index.intersection(model.index)
hours = hours[hours.month != 9]
mcf = mcf.loc[hours]

n = pypsa.Network(ROOT / "resources/de-backcast-2025/networks/backcast_2025.nc")
g = n.generators[n.generators.bus.map(n.buses.country) == "DE"]
clusters = pd.read_csv(HERE / "offshore_clusters_de.csv", comment="#")
share = clusters.groupby("node").mw.sum() / clusters.mw.sum()
off = g.index[g.carrier.str.startswith("offwind") & (g.p_nom > 0)]
built = g.loc[off].groupby("bus").p_nom.sum()
p_nom = g.p_nom.copy()
p_nom[off] = g.loc[off, "p_nom"] * (share.reindex(g.loc[off, "bus"]).fillna(0).values * built.sum()
                                    / built.reindex(g.loc[off, "bus"]).values)
gens = {"onwind": g.index[g.carrier == "onwind"], "offwind": off[p_nom[off] > 0]}
pmax = {t: n.generators_t.p_max_pu.loc[hours, gi].values for t, gi in gens.items()}
w = {t: p_nom[gi].values / p_nom[gi].sum() for t, gi in gens.items()}


def aggregate(tech, x, y):
    return np.interp(pmax[tech], x, y) @ w[tech]


def add_back_factor(y, share):
    """k such that available = y / (1 - k y / max y) has the given curtailed energy share."""
    lo, hi = 0.0, 0.95
    for _ in range(60):
        k = (lo + hi) / 2
        s = 1 - y.mean() / (y / (1 - k * y / y.max())).mean()
        lo, hi = (k, hi) if s < share else (lo, k)
    return k


from scipy.optimize import minimize  # noqa: E402


def exp_curve(x, ymax, c, p):
    return ymax * (1 - np.exp(-np.power(np.maximum(x, 0) / c, p)))


def tanh_curve(x, a, ymax):
    """Derate a at low wind (wakes, outages), smooth cap ymax at high wind."""
    return ymax * np.tanh(a * np.maximum(x, 0) / ymax)


CURVES = {"onwind": exp_curve, "offwind": tanh_curve}
X0["offwind"] = (0.8, 0.8)


table, result = {}, {}
for tech in ["onwind", "offwind"]:
    y_meas = mcf[tech].values
    k = add_back_factor(y_meas, CURTAILED[tech])
    target = np.sort(np.minimum(y_meas / (1 - k * y_meas / y_meas.max()), 1.0))
    before = pmax[tech] @ w[tech]

    curve = CURVES[tech]

    def loss(theta):
        if tech == "onwind" and not (0.3 < theta[0] <= 1.0 and 0.05 < theta[1] < 3 and 0.5 < theta[2] < 6):
            return 1e3
        if tech == "offwind" and not (0.2 < theta[0] < 2 and 0.3 < theta[1] <= 1.0):
            return 1e3
        after = np.sort(curve(pmax[tech], *theta) @ w[tech])
        return np.mean((after - target) ** 2) + 10 * (after.mean() - target.mean()) ** 2

    res = minimize(loss, X0[tech], method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-9, maxiter=2000))
    theta = res.x
    after = curve(pmax[tech], *theta) @ w[tech]
    x = np.linspace(0, 1, 101)
    table[tech] = pd.DataFrame({"x": x, "y": curve(x, *theta)})
    result[tech] = dict(before=before, after=after, target=target, measured=y_meas, k=k, theta=theta,
                        rmse=np.sqrt(np.mean((np.sort(after) - target) ** 2)))
    pars = (f"ymax={theta[0]:.3f} c={theta[1]:.3f} p={theta[2]:.3f}" if tech == "onwind"
            else f"a={theta[0]:.3f} ymax={theta[1]:.3f}")
    print(f"{tech}: {pars} | curtailed share "
          f"{CURTAILED[tech]:.1%} | mean CF model {before.mean():.3f} -> {after.mean():.3f}, target "
          f"{target.mean():.3f}, measured output {y_meas.mean():.3f} | duration-curve RMSE {result[tech]['rmse']:.3f}")

# --- figure ---------------------------------------------------------------------------------------
names = {"onwind": "Onshore wind", "offwind": "Offshore wind"}
fig, axes = plt.subplots(2, 2, figsize=(10, 7))
for j, tech in enumerate(["onwind", "offwind"]):
    t, r = table[tech], result[tech]
    ax = axes[0, j]
    ax.plot([0, 1], [0, 1], color=st.FAINT, lw=0.8, ls="--")
    ax.plot(t.x, t.y, color=st.BLUE, lw=1.8)
    ax.set_xlim(0, 1), ax.set_ylim(0, 1)
    ax.set_xlabel("p_max_pu of a generator in the model")
    ax.set_title(f"{names[tech]}: transfer curve, new p_max_pu", loc="left")
    label = ("y = {:.2f} (1 - exp(-(x/{:.2f})^{:.2f}))".format(*r["theta"]) if tech == "onwind"
             else "y = {1:.2f} tanh({0:.2f} x / {1:.2f})".format(*r["theta"]))
    ax.text(0.02, 0.97, label + ";  dashed: unchanged", transform=ax.transAxes, va="top", fontsize=7.5, color=st.TEXT)

    ax = axes[1, j]
    lines = [("measured output", r["measured"], st.TEXT, "-"),
             (f"target: measured + {CURTAILED[tech]:.0%} curtailed", r["target"], st.TEXT, "--"),
             ("model before", r["before"], st.NEUTRAL, "-"),
             ("model after", r["after"], st.BLUE, "-")]
    for lab, s, c, ls in lines:
        v = np.sort(s)[::-1]
        ax.plot(np.arange(len(v)) / len(v) * 100, v, color=c, lw=1.3, ls=ls)
    ax.set_ylim(0, 1)
    ax.set_xlabel("share of hours, % (2025, September left out)")
    ax.set_title(f"{names[tech]}, Germany: capacity factor, sorted hours", loc="left")
    st.legend_squares(ax, [(c, f"{lab} (mean {np.mean(s):.2f})") for lab, s, c, _ in lines], loc="upper right")
fig.savefig(HERE / "fit_wind.png", dpi=200)

print("\n# --- paste into workshop/calibration.py ---")
print(f"ONWIND_CURVE = ({', '.join(f'{v:.3f}' for v in result['onwind']['theta'])})  # ymax, c, p")
print(f"OFFWIND_CURVE = ({', '.join(f'{v:.3f}' for v in result['offwind']['theta'])})  # a, ymax")
