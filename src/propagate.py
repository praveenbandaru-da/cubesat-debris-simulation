from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sgp4.api import Satrec, jday


def to_jd_fr(dt):
    return jday(dt.year, dt.month, dt.day, dt.hour, dt.minute,
                dt.second + dt.microsecond / 1e6)


def time_grid(start_dt, duration_s, step_s):
    """Common UTC time base. Returns jd, fr arrays and offsets in seconds."""
    offsets = np.arange(0.0, duration_s + 0.5 * step_s, step_s)
    jd0, fr0 = to_jd_fr(start_dt)
    total = fr0 + offsets / 86400.0
    whole = np.floor(total)
    return jd0 + whole, total - whole, offsets


def propagate_tle(line1, line2, jd, fr):
    """SGP4 for one object. Returns r (n,3) km, v (n,3) km/s, err (n,). TEME frame.
    Samples with an SGP4 error code are set to NaN."""
    sat = Satrec.twoline2rv(line1, line2)
    err, r, v = sat.sgp4_array(jd, fr)
    bad = err != 0
    r[bad] = np.nan
    v[bad] = np.nan
    return r, v, err


def resolve_start(cfg_time, df):
    if str(cfg_time["start_utc"]).lower() == "auto":
        return pd.to_datetime(df["epoch_utc"]).max().to_pydatetime().replace(microsecond=0)
    dt = datetime.fromisoformat(str(cfg_time["start_utc"]))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def main(cfg_path="config/scenario.yaml", demo_hours=1.0):
    cfg = yaml.safe_load(open(cfg_path))
    proc = Path(cfg["ingest"]["processed_dir"])
    t = cfg["time"]

    df = pd.read_csv(proc / "shortlist.csv")
    start = resolve_start(t, df)
    epochs = pd.to_datetime(df["epoch_utc"])
    age_days = (pd.Timestamp(start) - epochs).dt.total_seconds() / 86400.0
    print(f"simulation start (UTC): {start.isoformat()}")
    print(f"TLE epoch age at start: median {age_days.median():.2f} d, max {age_days.max():.2f} d")
    print(f"objects older than {t['max_epoch_age_days']} d: {(age_days > t['max_epoch_age_days']).sum()}")

    jd, fr, off = time_grid(start, demo_hours * 3600.0, t["step_s"])
    print(f"demo grid: {len(jd)} steps, step {t['step_s']} s")

    n_err_objects, rows = 0, []
    for k, rec in enumerate(df.itertuples()):
        r, v, err = propagate_tle(rec.line1, rec.line2, jd, fr)
        if (err != 0).any():
            n_err_objects += 1
        if k < 3:
            for i in range(len(jd)):
                ts = start + timedelta(seconds=float(off[i]))
                rows.append([ts.isoformat(), rec.norad_id, *r[i], *v[i]])

    print(f"objects with at least one SGP4 error: {n_err_objects} of {len(df)}")
    out = Path("outputs"); out.mkdir(exist_ok=True)
    cols = ["utc", "norad_id", "x_km", "y_km", "z_km", "vx_kms", "vy_kms", "vz_kms"]
    pd.DataFrame(rows, columns=cols).to_csv(out / "sgp4_sample_states.csv", index=False)
    print("wrote outputs/sgp4_sample_states.csv (TEME frame, km, km/s)")


if __name__ == "__main__":
    main()