import math

MU_KM3_S2 = 398600.4418     # Earth gravitational parameter
RE_KM = 6378.137            # Earth equatorial radius

def semi_major_axis(mean_motion_rev_day):
    n = mean_motion_rev_day * 2.0 * math.pi / 86400.0   # rad/s
    return (MU_KM3_S2 / n**2) ** (1.0 / 3.0)

def perigee_apogee_radius(a_km, ecc):
    return a_km * (1.0 - ecc), a_km * (1.0 + ecc)

def period_s(a_km):
    return 2.0 * math.pi * math.sqrt(a_km**3 / MU_KM3_S2)