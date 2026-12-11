"""Loading of the model lines along the transmission elements BNetzA lists as most overloaded
(Quartalsbericht Netzengpassmanagement Q4 2023, Tabelle 6). Read-only on a solved week.

usage: python workshop/notes/grid/diag_corridors.py <results dir> <monday>
"""
import sys
import numpy as np
import pandas as pd
import pypsa

# substations (lat, lon), approximate
SUB = {
    "Doerpen": (52.96, 7.33), "Meppen": (52.69, 7.29), "Hanekenfaehr": (52.49, 7.33),
    "Ovenstaedt": (52.40, 8.88), "Bechterdissen": (52.00, 8.62), "Ganderkesee": (53.03, 8.55),
    "StHuelfe": (52.60, 8.53), "Dollern": (53.55, 9.53), "Sottrum": (53.11, 9.22),
    "Landesbergen": (52.56, 9.13), "Wuergassen": (51.64, 9.39), "Bergshausen": (51.26, 9.51),
    "Borken": (51.05, 9.28), "Grosskrotzenburg": (50.08, 8.98), "Wahle": (52.27, 10.33),
    "Grohnde": (52.03, 9.40), "Mecklar": (50.93, 9.72), "Dipperz": (50.55, 9.80),
    "Neuenhagen": (52.53, 13.70), "Vierraden": (53.09, 14.31), "Pasewalk": (53.50, 13.98),
    "Stadorf": (52.93, 10.52), "Krummel": (53.41, 10.41), "Helmstedt": (52.22, 11.0), "Wolmirstedt": (52.25, 11.63),
}
PAIRS = [("Doerpen", "Hanekenfaehr"), ("Ovenstaedt", "Bechterdissen"), ("Neuenhagen", "Pasewalk"),
         ("Ganderkesee", "StHuelfe"), ("Dollern", "Sottrum"), ("Landesbergen", "Sottrum"),
         ("Wuergassen", "Bergshausen"), ("Bergshausen", "Borken"), ("Wahle", "Stadorf"),
         ("Grohnde", "Bergshausen"), ("Dipperz", "Grosskrotzenburg"), ("Stadorf", "Krummel"),
         ("Mecklar", "Dipperz"), ("Wahle", "Mecklar"), ("Landesbergen", "Ovenstaedt"), ("Helmstedt", "Wolmirstedt")]

if __name__ == "__main__":
    res, week = sys.argv[1], sys.argv[2]
    g = pypsa.Network(f"{res}/backcast/weeks/{week}/solved_grid.nc")
    de = g.buses.index[(g.buses.country == "DE") & (g.buses.carrier == "AC")]
    xy = g.buses.loc[de, ["y", "x"]]
    sl = g.snapshots >= pd.Timestamp(week) - pd.Timedelta(hours=1)
    lim = g.lines.s_nom * g.lines.s_max_pu
    load = (g.lines_t.p0.abs().loc[sl] / lim)


    def node(name):
        la, lo = SUB[name]
        d = (xy.y - la) ** 2 + ((xy.x - lo) * np.cos(np.radians(la))) ** 2
        return d.idxmin()


    rows = []
    for a, b in PAIRS:
        na, nb = node(a), node(b)
        if na == nb:
            rows.append((f"{a}-{b}", na, nb, "same cluster", np.nan, np.nan, np.nan))
            continue
        L = g.lines.index[((g.lines.bus0 == na) & (g.lines.bus1 == nb)) | ((g.lines.bus0 == nb) & (g.lines.bus1 == na))]
        if len(L) == 0:
            rows.append((f"{a}-{b}", na, nb, "no direct line", np.nan, np.nan, np.nan))
            continue
        l = L[0]
        rows.append((f"{a}-{b}", na, nb, l, round(lim[l]), round(load[l].mean(), 2), round((load[l] >= 0.99).mean(), 2)))
    print(pd.DataFrame(rows, columns=["element", "bus0", "bus1", "line", "limit_MW", "mean_load", "share_h_at_limit"]).to_string())
