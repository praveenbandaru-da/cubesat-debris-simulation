import sys
sys.path.insert(0, "src")
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from proximity import relative_terms, context, pair_states


def test_closing_speed_sign():
    z = np.zeros(3)
    _, _, rho, c = relative_terms(z, z, np.array([10.0, 0, 0]), np.array([-1.0, 0, 0]))
    assert abs(rho - 10) < 1e-12 and abs(c - 1) < 1e-12      # approaching: positive
    _, _, rho, c = relative_terms(z, z, np.array([10.0, 0, 0]), np.array([1.0, 0, 0]))
    assert abs(c + 1) < 1e-12                                # receding: negative


def test_closing_speed_matches_range_derivative():
    z = np.zeros(3)
    r0, v = np.array([100.0, 5.0, 0.0]), np.array([-7.0, 0.0, 0.0])
    dt = 1e-4
    _, _, rho0, c = relative_terms(z, z, r0, v)
    _, _, rho1, _ = relative_terms(z, z, r0 + v * dt, v)
    assert abs((rho1 - rho0) / dt + c) < 1e-3                # closing = -d(rho)/dt


def test_tca_matches_fine_scan():
    rpt = Path("outputs/close_approach_report.csv")
    if not rpt.exists():
        pytest.skip("run proximity.py first")
    cfg = yaml.safe_load(open("config/scenario.yaml"))
    df, start, dur, offs, sol, jd0, fr0 = context(cfg)
    top = pd.read_csv(rpt).iloc[0]
    rec = df[df.norad_id == int(top["norad_id"])].iloc[0]
    t0 = float(top["tca_offset_s"])
    fine = np.arange(max(0.0, t0 - 120), min(dur, t0 + 120) + 0.01, 0.05)
    rc, vc, rd, vd = pair_states(rec.line1, rec.line2, jd0, fr0, sol, fine)
    d = np.linalg.norm(rd - rc, axis=1)
    assert float(top["miss_km"]) <= d.min() + 0.02
    assert d.min() - float(top["miss_km"]) < 0.5
    assert abs(fine[np.argmin(d)] - t0) < 1.0