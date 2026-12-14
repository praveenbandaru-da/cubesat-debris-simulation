import sys
sys.path.insert(0, "src")
import numpy as np
import pandas as pd
from datetime import datetime
from sgp4.api import Satrec
from orbit_utils import MU_KM3_S2
from propagate import to_jd_fr, propagate_tle, time_grid


def _rows(n=50):
    return pd.read_csv("data/processed/cleaned.csv").head(n)


def test_radius_and_speed_at_epoch_match_elements():
    for rec in _rows().itertuples():
        ep = datetime.fromisoformat(rec.epoch_utc)
        jd, fr = to_jd_fr(ep)
        r, v, err = propagate_tle(rec.line1, rec.line2, np.array([jd]), np.array([fr]))
        assert err[0] == 0
        rn, vn = np.linalg.norm(r[0]), np.linalg.norm(v[0])
        assert rec.perigee_km - 30 <= rn <= rec.apogee_km + 30
        v_visviva = np.sqrt(MU_KM3_S2 * (2.0 / rn - 1.0 / rec.a_km))
        assert abs(vn - v_visviva) / v_visviva < 0.01


def test_array_matches_single_call():
    rec = next(_rows(1).itertuples())
    start = datetime.fromisoformat(rec.epoch_utc)
    jd, fr, _ = time_grid(start, 600.0, 60.0)
    r, v, err = propagate_tle(rec.line1, rec.line2, jd, fr)
    sat = Satrec.twoline2rv(rec.line1, rec.line2)
    e, r1, v1 = sat.sgp4(float(jd[3]), float(fr[3]))
    assert e == 0
    assert np.allclose(r[3], r1, atol=1e-9)