from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.integrate import solve_ivp
from scipy.optimize import minimize_scalar
from sgp4.api import Satrec

from cubesat import accel, initial_state
from propagate import propagate_tle, resolve_start, to_jd_fr


def jd_fr(jd0, fr0, t):
    """Julian date parts for offsets t (seconds after start)."""
    tot = fr0 + np.asarray(t, dtype=float) / 86400.0
    whole = np.floor(tot)
    return jd0 + whole, tot - whole


def cubesat_solution(cs, duration_s):
    """Continuous CubeSat trajectory (dense output), TEME, km and km/s."""
    r0, v0 = initial_state(cs)
    use_j2 = cs.get("use_j2", True)

    def f(t, y):
        return np.concatenate([y[3:], accel(y[:3], use_j2)])

    sol = solve_ivp(f, (0.0, float(duration_s)), np.concatenate([r0, v0]),
                    method="DOP853", rtol=1e-10, atol=1e-9, dense_output=True)
    if not sol.success:
        raise RuntimeError(sol.message)
    return sol.sol


def relative_terms(rc, vc, rd, vd):
    rel_r = rd - rc
    rel_v = vd - vc
    rho = np.linalg.norm(rel_r, axis=-1)
    closing = -np.sum(rel_r * rel_v, axis=-1) / rho   # positive = approaching
    return rel_r, rel_v, rho, closing


def context(cfg):
    df = pd.read_csv(Path(cfg["ingest"]["processed_dir"]) / "shortlist.csv")
    t = cfg["time"]
    start = resolve_start(t, df)
    dur = t["duration_days"] * 86400.0
    offs = np.arange(0.0, dur + 0.5 * t["step_s"], t["step_s"])
    sol = cubesat_solution(cfg["cubesat"], dur)
    jd0, fr0 = to_jd_fr(start)
    return df, start, dur, offs, sol, jd0, fr0


def pair_states(l1, l2, jd0, fr0, sol, offs):
    jd, fr = jd_fr(jd0, fr0, offs)
    rd, vd, _ = propagate_tle(l1, l2, jd, fr)
    cs = sol(offs).T
    return cs[:, :3], cs[:, 3:], rd, vd


def refine_tca(sat, jd0, fr0, sol, lo, hi):
    def rho(t):
        jd, fr = jd_fr(jd0, fr0, t)
        e, r, _ = sat.sgp4(float(jd), float(fr))
        if e != 0:
            return 1e9
        return float(np.linalg.norm(np.array(r) - sol(t)[:3]))

    res = minimize_scalar(rho, bounds=(lo, hi), method="bounded", options={"xatol": 1e-3})
    return float(res.x), float(res.fun)


def state_frame(start, offs, rc, vc, rd, vd):
    rel_r, rel_v, rho, closing = relative_terms(rc, vc, rd, vd)
    cols = {"utc": [(start + timedelta(seconds=float(s))).isoformat() for s in offs],
            "t_s": offs}
    for pre, p, v in (("cubesat", rc, vc), ("debris", rd, vd), ("rel", rel_r, rel_v)):
        for i, ax in enumerate("xyz"):
            cols[f"{pre}_{ax}_km"] = p[:, i]
        for i, ax in enumerate("xyz"):
            cols[f"{pre}_v{ax}_kms"] = v[:, i]
    cols["separation_km"] = rho
    cols["closing_speed_kms"] = closing
    return pd.DataFrame(cols)


def main(cfg_path="config/scenario.yaml"):
    cfg = yaml.safe_load(open(cfg_path))
    px = cfg["proximity"]
    df, start, dur, offs, sol, jd0, fr0 = context(cfg)
    n, nsteps = len(df), len(offs)
    jd, fr = jd_fr(jd0, fr0, offs)
    cs = sol(offs).T
    Path("outputs/telemetry").mkdir(parents=True, exist_ok=True)

    print(f"start UTC: {start.isoformat()}  steps: {nsteps}  objects: {n}")

    # 1. separation matrix (true, unscaled km)
    rho = np.full((n, nsteps), np.inf)
    for k, rec in enumerate(df.itertuples()):
        r, v, err = propagate_tle(rec.line1, rec.line2, jd, fr)
        d = np.linalg.norm(r - cs[:, :3], axis=1)
        rho[k] = np.where(np.isnan(d), np.inf, d)
    print("separation matrix done")

    # 2. TCA and miss distance per object: coarse minima, then refine
    rows = []
    for k, rec in enumerate(df.itertuples()):
        row = rho[k]
        if not np.isfinite(row).any():
            continue
        mid = (row[1:-1] < row[:-2]) & (row[1:-1] <= row[2:])
        cand = list(np.where(mid)[0] + 1)
        if row[0] < row[1]:
            cand.append(0)
        if row[-1] < row[-2]:
            cand.append(nsteps - 1)
        cand = [i for i in cand if row[i] < px["refine_below_km"]] or [int(np.argmin(row))]
        sat = Satrec.twoline2rv(rec.line1, rec.line2)
        best_miss, best_t = np.inf, None
        for i in cand:
            lo, hi = offs[max(i - 1, 0)], offs[min(i + 1, nsteps - 1)]
            tt, dd = refine_tca(sat, jd0, fr0, sol, lo, hi)
            if dd < best_miss:
                best_miss, best_t = dd, tt
        jdt, frt = jd_fr(jd0, fr0, best_t)
        _, rr, vv = sat.sgp4(float(jdt), float(frt))
        sc = sol(best_t)
        rel_speed = float(np.linalg.norm(np.array(vv) - sc[3:]))
        rows.append({"norad_id": rec.norad_id, "name": rec.name, "source_group": rec.source_group,
                     "tca_utc": (start + timedelta(seconds=best_t)).isoformat(),
                     "tca_offset_s": round(best_t, 3), "miss_km": round(best_miss, 4),
                     "rel_speed_kms": round(rel_speed, 4)})

    rep = pd.DataFrame(rows).sort_values("miss_km").reset_index(drop=True)
    flagged = rep[rep.miss_km <= px["flag_miss_km"]]
    if len(flagged) < px["flag_top_k"]:
        flagged = rep.head(px["flag_top_k"])
    rep["flagged"] = rep.index.isin(flagged.index)
    rep.to_csv("outputs/close_approach_report.csv", index=False)
    print("\n--- 10 smallest miss distances ---")
    print(rep.head(10).to_string(index=False))
    print(f"\nflagged: {len(flagged)} (rule: miss <= {px['flag_miss_km']} km, "
          f"fallback: nearest {px['flag_top_k']})")

    # 3. per-step ranking of the nearest top_n objects
    top_n = px["top_n"]
    order = np.argsort(rho, axis=0)[:top_n]
    srt = np.sort(order, axis=0)
    changes = int(np.any(srt[:, 1:] != srt[:, :-1], axis=0).sum())
    print(f"\nranking: top {top_n} set changed at {changes} of {nsteps - 1} steps")

    uniq = np.unique(order)
    R = np.zeros((len(uniq), nsteps, 3))
    V = np.zeros((len(uniq), nsteps, 3))
    for i, k in enumerate(uniq):
        rec = df.iloc[k]
        R[i], V[i], _ = propagate_tle(rec.line1, rec.line2, jd, fr)
    lut = np.zeros(n, dtype=int)
    lut[uniq] = np.arange(len(uniq))
    frames = []
    for j in range(top_n):
        idx = order[j]
        ii = lut[idx]
        f = state_frame(start, offs, cs[:, :3], cs[:, 3:], R[ii, np.arange(nsteps)], V[ii, np.arange(nsteps)])
        f.insert(2, "rank", j + 1)
        f.insert(3, "norad_id", df["norad_id"].values[idx])
        f.insert(4, "name", df["name"].values[idx])
        frames.append(f)
    full = pd.concat(frames).sort_values(["t_s", "rank"]).reset_index(drop=True)
    full.to_csv("outputs/full_run_states.csv", index=False)
    print(f"wrote outputs/full_run_states.csv ({len(full)} rows)")

    # 4. higher-resolution telemetry around TCA for flagged objects
    w = px["telemetry_window_min"] * 60.0
    step = px["telemetry_step_s"]
    for fr_row in flagged.itertuples():
        rec = df[df.norad_id == fr_row.norad_id].iloc[0]
        lo = max(0.0, fr_row.tca_offset_s - w)
        hi = min(dur, fr_row.tca_offset_s + w)
        toffs = np.arange(lo, hi + 0.5 * step, step)
        rc, vc, rd, vd = pair_states(rec.line1, rec.line2, jd0, fr0, sol, toffs)
        tel = state_frame(start, toffs, rc, vc, rd, vd)
        path = f"outputs/telemetry/telemetry_{fr_row.norad_id}.csv"
        tel.to_csv(path, index=False)
        print(f"wrote {path} (min separation in file: {tel.separation_km.min():.3f} km)")


if __name__ == "__main__":
    main()