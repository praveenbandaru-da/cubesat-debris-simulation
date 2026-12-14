import sys
sys.path.insert(0, "src")
import hashlib

import numpy as np
import pandas as pd
import yaml

from make_playback import display_distance, build_playback


def _sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def test_display_distance_monotonic_and_bounded():
    rho = np.array([1.0, 10.0, 100.0, 1000.0, 3000.0])
    d = display_distance(rho, 3.0, 12.0, 10.0, 3000.0)
    assert np.all(np.diff(d) > 0)
    assert abs(d[-1] - 12.0) < 1e-9 and d[0] > 3.0


def test_scaling_does_not_touch_calculations():
    n = yaml.safe_load(open("config/scenario.yaml"))["proximity"]["top_n"]
    full = pd.read_csv("outputs/full_run_states.csv")
    h0 = _sha("outputs/full_run_states.csv")
    a = build_playback(full, n, {"d_min": 3, "d_max": 12, "rho0_km": 10, "rho_max_km": "auto"})
    b = build_playback(full, n, {"d_min": 1, "d_max": 40, "rho0_km": 50, "rho_max_km": "auto"})
    assert h0 == _sha("outputs/full_run_states.csv")
    assert np.array_equal(a.true_distance_km.values, b.true_distance_km.values)
    assert not np.allclose(a.display_distance.values, b.display_distance.values)


def test_true_direction_preserved():
    n = yaml.safe_load(open("config/scenario.yaml"))["proximity"]["top_n"]
    full = pd.read_csv("outputs/full_run_states.csv")
    a = build_playback(full, n, {"d_min": 3, "d_max": 12, "rho0_km": 10, "rho_max_km": "auto"})
    m = a.merge(full[["t_s", "norad_id", "rel_x_km", "rel_y_km", "rel_z_km", "separation_km"]],
                on=["t_s", "norad_id"])
    true_dir = m[["rel_x_km", "rel_y_km", "rel_z_km"]].values / m["separation_km"].values[:, None]
    disp = m[["disp_x", "disp_y", "disp_z"]].values
    disp_dir = disp / np.linalg.norm(disp, axis=1)[:, None]
    assert np.allclose(disp_dir, true_dir, atol=1e-9)