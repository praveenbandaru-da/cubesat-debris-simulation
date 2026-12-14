import sys
sys.path.insert(0, "src")
import numpy as np
from cubesat import propagate_cubesat, initial_state
from orbit_utils import MU_KM3_S2, RE_KM, period_s

CS = {"altitude_km": 800, "ecc": 0.0, "inclination_deg": 85,
      "raan_deg": 30, "arg_latitude_deg": 10, "use_j2": False}


def test_initial_radius_and_inclination():
    r, v = initial_state(CS)
    assert abs(np.linalg.norm(r) - (RE_KM + 800)) < 1e-9
    h = np.cross(r, v)
    inc = np.degrees(np.arccos(h[2] / np.linalg.norm(h)))
    assert abs(inc - 85) < 1e-9


def test_period_closes_orbit_without_j2():
    T = period_s(RE_KM + 800)
    r, v = propagate_cubesat(CS, np.array([0.0, T]))
    assert np.linalg.norm(r[1] - r[0]) < 1e-3


def test_energy_conserved_without_j2():
    off = np.arange(0.0, 6 * 3600.0, 60.0)
    r, v = propagate_cubesat(CS, off)
    e = 0.5 * np.sum(v**2, axis=1) - MU_KM3_S2 / np.linalg.norm(r, axis=1)
    assert (e.max() - e.min()) / abs(e[0]) < 1e-9


def test_changing_altitude_changes_trajectory():
    off = np.arange(0.0, 3600.0, 60.0)
    r1, _ = propagate_cubesat(CS, off)
    r2, _ = propagate_cubesat({**CS, "altitude_km": 700}, off)
    assert np.linalg.norm(r1[-1] - r2[-1]) > 100.0