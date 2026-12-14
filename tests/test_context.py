import sys
sys.path.insert(0, "src")
import numpy as np
import pandas as pd

from make_context import build_context


def test_context_vectors():
    c = build_context(pd.read_csv("outputs/full_run_states.csv"))
    nadir = c[["nadir_x", "nadir_y", "nadir_z"]].values
    normal = c[["normal_x", "normal_y", "normal_z"]].values
    assert np.allclose(np.linalg.norm(nadir, axis=1), 1.0)
    assert np.allclose(np.linalg.norm(normal, axis=1), 1.0)
    assert np.max(np.abs(np.sum(nadir * normal, axis=1))) < 1e-9   # nadir lies in the orbit plane
    assert abs(c.altitude_km.iloc[0] - 800.0) < 1e-6