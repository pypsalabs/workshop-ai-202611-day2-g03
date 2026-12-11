"""Annual 2025 reservoir inflow and electricity demand per country, from the model's own inputs.

Feeds RESERVOIR_ANNUAL in workshop/calibration.py (reservoir_release_budget). Inflow comes from the 2025
weather (runoff), demand from the model's 2025 load: inputs of the model, not observed market outcomes.

usage: pixi run python workshop/notes/hydro/annual_totals.py [run]   (default de-backcast-2025-nordic)
"""
import sys

import pypsa

run = sys.argv[1] if len(sys.argv) > 1 else "de-backcast-2025-nordic"
n = pypsa.Network(f"resources/{run}/networks/backcast_2025.nc")
su = n.storage_units
hydro = su.index[su.carrier == "hydro"]
cc = su.bus.map(n.buses.country)
inflow = n.storage_units_t.inflow.reindex(columns=hydro).fillna(0).sum().groupby(cc[hydro]).sum() / 1e6
demand = n.loads_t.p_set.sum().groupby(n.loads.bus.map(n.buses.country)).sum() / 1e6
for c in ["NO", "SE", "AT", "CH", "FR"]:
    print(f'    "{c}": ({inflow.get(c, 0):.1f}, {demand[c]:.1f}),')
