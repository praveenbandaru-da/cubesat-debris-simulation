import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from proximity import context, pair_states, relative_terms


def verify(norad, rpt, df, offs, sol, jd0, fr0, dur):
    row = rpt[rpt.norad_id == norad].iloc[0]
    rec = df[df.norad_id == norad].iloc[0]
    t0 = float(row.tca_offset_s)

    rc, vc, rd, vd = pair_states(rec.line1, rec.line2, jd0, fr0, sol, offs)
    coarse_min = float(np.linalg.norm(rd - rc, axis=1).min())

    fine = np.arange(max(0.0, t0 - 120), min(dur, t0 + 120) + 0.01, 0.05)
    rc, vc, rd, vd = pair_states(rec.line1, rec.line2, jd0, fr0, sol, fine)
    _, _, rho, clo = relative_terms(rc, vc, rd, vd)
    k = int(np.argmin(rho))

    tel = pd.read_csv(f"outputs/telemetry/telemetry_{norad}.csv")
    return {
        "norad_id": norad,
        "tca_utc": row.tca_utc,
        "miss_report_km": float(row.miss_km),
        "coarse_60s_min_km": round(coarse_min, 3),
        "fine_0.05s_min_km": round(float(rho[k]), 4),
        "telemetry_5s_min_km": round(float(tel.separation_km.min()), 4),
        "tca_report_s": round(t0, 2),
        "tca_fine_s": round(float(fine[k]), 2),
        "closing_120s_before_kms": round(float(clo[0]), 3),
        "closing_120s_after_kms": round(float(clo[-1]), 3),
    }


def main(ids=(36206, 32111, 30346, 31338)):
    cfg = yaml.safe_load(open("config/scenario.yaml"))
    df, start, dur, offs, sol, jd0, fr0 = context(cfg)
    rpt = pd.read_csv("outputs/close_approach_report.csv")
    rows = [verify(int(i), rpt, df, offs, sol, jd0, fr0, dur) for i in ids]
    out = pd.DataFrame(rows)
    out.to_csv("outputs/close_pass_verification.csv", index=False)
    print(out.T.to_string())


if __name__ == "__main__":
    main()