"""Compare two CubeSat runs that differ in altitude and save the evidence table."""
import sys

import numpy as np
import pandas as pd

from orbit_utils import RE_KM, period_s


def main(alt_a=800, alt_b=700):
    a = pd.read_csv(f"outputs/cubesat_states_alt{alt_a}.csv")
    b = pd.read_csv(f"outputs/cubesat_states_alt{alt_b}.csv")
    assert len(a) == len(b), "both runs must use the same time grid"
    ra = a[["x_km", "y_km", "z_km"]].values
    rb = b[["x_km", "y_km", "z_km"]].values
    d = np.linalg.norm(ra - rb, axis=1)
    step = float(a["t_s"].iloc[1] - a["t_s"].iloc[0])

    rows = []
    for h in (0, 1, 6, 12, 24, 48, 72):
        i = int(round(h * 3600.0 / step))
        if i >= len(a):
            continue
        rows.append({
            "t_hours": h,
            "utc": a["utc"].iloc[i],
            "separation_km": round(float(d[i]), 1),
            f"radius_alt{alt_a}_km": round(float(np.linalg.norm(ra[i])), 1),
            f"radius_alt{alt_b}_km": round(float(np.linalg.norm(rb[i])), 1),
        })
    out = pd.DataFrame(rows)
    out.to_csv("outputs/orbit_comparison.csv", index=False)

    print(out.to_string(index=False))
    for alt in (alt_a, alt_b):
        print(f"altitude {alt} km: two-body period {period_s(RE_KM + alt) / 60:.2f} min")
    print("wrote outputs/orbit_comparison.csv")


if __name__ == "__main__":
    args = [int(x) for x in sys.argv[1:3]]
    main(*args)