import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.integrate import solve_ivp

from orbit_utils import MU_KM3_S2, RE_KM, period_s
from propagate import resolve_start

J2 = 1.08263e-3


def initial_state(cs):
    """Position/velocity (km, km/s) in the inertial TEME frame at the start time."""
    if cs.get("ecc", 0.0) != 0.0:
        raise NotImplementedError("circular orbits only")
    a = RE_KM + cs["altitude_km"]
    v_circ = np.sqrt(MU_KM3_S2 / a)
    u = np.radians(cs["arg_latitude_deg"])
    inc = np.radians(cs["inclination_deg"])
    raan = np.radians(cs["raan_deg"])

    r_pf = a * np.array([np.cos(u), np.sin(u), 0.0])
    v_pf = v_circ * np.array([-np.sin(u), np.cos(u), 0.0])

    ci, si = np.cos(inc), np.sin(inc)
    co, so = np.cos(raan), np.sin(raan)
    rx = np.array([[1, 0, 0], [0, ci, -si], [0, si, ci]])
    rz = np.array([[co, -so, 0], [so, co, 0], [0, 0, 1]])
    rot = rz @ rx
    return rot @ r_pf, rot @ v_pf


def accel(r, use_j2):
    rn = np.linalg.norm(r)
    a = -MU_KM3_S2 * r / rn**3
    if use_j2:
        z2 = (r[2] / rn) ** 2
        k = 1.5 * J2 * MU_KM3_S2 * RE_KM**2 / rn**5
        a = a + k * np.array([r[0] * (5 * z2 - 1), r[1] * (5 * z2 - 1), r[2] * (5 * z2 - 3)])
    return a


def propagate_cubesat(cs, offsets_s):
    r0, v0 = initial_state(cs)
    use_j2 = cs.get("use_j2", True)

    def f(t, y):
        return np.concatenate([y[3:], accel(y[:3], use_j2)])

    sol = solve_ivp(f, (0.0, float(offsets_s[-1])), np.concatenate([r0, v0]),
                    t_eval=offsets_s, method="DOP853", rtol=1e-10, atol=1e-9)
    if not sol.success:
        raise RuntimeError(sol.message)
    return sol.y[:3].T, sol.y[3:].T


def main(cfg_path="config/scenario.yaml", altitude_override=None):
    cfg = yaml.safe_load(open(cfg_path))
    cs = dict(cfg["cubesat"])
    if altitude_override is not None:
        cs["altitude_km"] = float(altitude_override)
    t = cfg["time"]

    df = pd.read_csv(Path(cfg["ingest"]["processed_dir"]) / "shortlist.csv")
    start = resolve_start(t, df)
    dur = t["duration_days"] * 86400.0
    offsets = np.arange(0.0, dur + 0.5 * t["step_s"], t["step_s"])

    r, v = propagate_cubesat(cs, offsets)
    rn = np.linalg.norm(r, axis=1)
    print(f"start UTC: {start.isoformat()}")
    print(f"altitude {cs['altitude_km']} km, inc {cs['inclination_deg']} deg, J2 {cs.get('use_j2', True)}")
    print(f"period (two-body): {period_s(RE_KM + cs['altitude_km']) / 60:.2f} min")
    print(f"radius min/max: {rn.min():.3f} / {rn.max():.3f} km, steps: {len(offsets)}")

    utc = [(start + timedelta(seconds=float(s))).isoformat() for s in offsets]
    out = pd.DataFrame({"utc": utc, "t_s": offsets,
                        "x_km": r[:, 0], "y_km": r[:, 1], "z_km": r[:, 2],
                        "vx_kms": v[:, 0], "vy_kms": v[:, 1], "vz_kms": v[:, 2]})
    Path("outputs").mkdir(exist_ok=True)
    path = f"outputs/cubesat_states_alt{int(cs['altitude_km'])}.csv"
    out.to_csv(path, index=False)
    print("wrote", path)


if __name__ == "__main__":
    main(altitude_override=sys.argv[1] if len(sys.argv) > 1 else None)