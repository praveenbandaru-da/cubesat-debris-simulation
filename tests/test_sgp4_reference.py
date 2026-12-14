import sys
sys.path.insert(0, "src")
import numpy as np
from sgp4.api import Satrec
from propagate import propagate_tle

L1 = "1 00005U 58002B   00179.78495062  .00000023  00000-0  28098-4 0  4753"
L2 = "2 00005  34.2682 348.7242 1859667 331.7664  19.3264 10.82419157413667"

# minutes since epoch -> (position km, velocity km/s), TEME, WGS-72
REF = {
    0.0: ([7022.46529266, -1400.08296755, 0.03995155],
          [1.893841015, 6.405893759, 4.534807250]),
    360.0: ([-7154.03120202, -3783.17682504, -3536.19412294],
            [4.741887409, -4.151817765, -2.093935425]),
}


def test_vallado_reference_satellite_00005():
    sat = Satrec.twoline2rv(L1, L2)
    worst_r = worst_v = 0.0
    for tsince, (r_ref, v_ref) in REF.items():
        tot = sat.jdsatepochF + tsince / 1440.0
        whole = np.floor(tot)
        jd = np.array([sat.jdsatepoch + whole])
        fr = np.array([tot - whole])
        r, v, err = propagate_tle(L1, L2, jd, fr)
        assert err[0] == 0
        worst_r = max(worst_r, float(np.linalg.norm(r[0] - r_ref)))
        worst_v = max(worst_v, float(np.linalg.norm(v[0] - v_ref)))
    print(f"\nSGP4 reference: max position error {worst_r * 1000:.4f} m, "
          f"max velocity error {worst_v * 1e6:.4f} mm/s")
    assert worst_r < 1e-3      # under 1 m
    assert worst_v < 1e-5      # under 1 cm/s