"""Run the whole prototype end to end:  python src\\run_pipeline.py"""
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import yaml

STAGES = [
    ("1/9 download or reuse the frozen TLE snapshot", "download_tle.py"),
    ("2/9 ingest, validate, de-duplicate", "ingest.py"),
    ("3/9 perigee-apogee screening", "screening.py"),
    ("4/9 SGP4 propagation check", "propagate.py"),
    ("5/9 CubeSat trajectory", "cubesat.py"),
    ("6/9 proximity, TCA and ranking", "proximity.py"),
    ("7/9 Blender playback file", "make_playback.py"),
    ("8/9 Blender context file", "make_context.py"),
    ("9/9 close-pass verification", "verify_close_pass.py"),
]


def run_stage(title, script):
    print(f"\n=== {title} ===", flush=True)
    t0 = time.time()
    subprocess.run([sys.executable, str(Path("src") / script)], check=True)
    return time.time() - t0


def build_summary(cfg):
    proc = Path(cfg["ingest"]["processed_dir"])
    cleaned = pd.read_csv(proc / "cleaned.csv")
    short = pd.read_csv(proc / "shortlist.csv")
    rej = proc / "rejected.csv"
    n_rej = len(pd.read_csv(rej)) if rej.exists() else 0
    rpt = pd.read_csv("outputs/close_approach_report.csv")
    full = pd.read_csv("outputs/full_run_states.csv")
    first = full[full["t_s"] == full["t_s"].min()].sort_values("rank")
    cs, t = cfg["cubesat"], cfg["time"]

    L = ["# Run summary", ""]
    L.append(f"- CubeSat: {cs['altitude_km']} km, inclination {cs['inclination_deg']} deg, RAAN {cs['raan_deg']} deg")
    L.append(f"- Window: {t['duration_days']} days, step {t['step_s']} s, start {full['utc'].iloc[0]}")
    L.append(f"- Valid unique TLE records: {len(cleaned)} (rejected rows: {n_rej})")
    L.append(f"- After perigee-apogee screening: {len(short)} ({len(cleaned) - len(short)} removed)")
    before = cleaned.groupby("source_group").size()
    after = short.groupby("source_group").size()
    for g in before.index:
        L.append(f"  - {g}: {before[g]} -> {int(after.get(g, 0))}")
    L.append(f"- Flagged close approaches: {int(rpt['flagged'].sum())}")
    L += ["", "## Closest approaches", "",
          "| NORAD ID | TCA (UTC) | Miss (km) | Rel. speed (km/s) |", "|---|---|---|---|"]
    for r in rpt.head(10).itertuples():
                L.append(f"| {r.norad_id} | {pd.Timestamp(r.tca_utc).round('s').strftime('%Y-%m-%d %H:%M:%S')} | {r.miss_km:.3f} | {r.rel_speed_kms:.2f} |")
    L += ["", "## Ranked nearest objects at the start time", "",
          "| Rank | NORAD ID | Name | Separation (km) | Closing speed (km/s) |", "|---|---|---|---|---|"]
    for r in first.itertuples():
        L.append(f"| {r.rank} | {r.norad_id} | {r.name} | {r.separation_km:.1f} | {r.closing_speed_kms:.3f} |")
    return "\n".join(L) + "\n"


def main():
    cfg = yaml.safe_load(open("config/scenario.yaml"))
    timings = []
    for title, script in STAGES:
        try:
            timings.append((title, run_stage(title, script)))
        except subprocess.CalledProcessError as e:
            print(f"\nFAILED at stage: {title} (exit code {e.returncode})")
            sys.exit(1)
    text = build_summary(cfg)
    Path("outputs").mkdir(exist_ok=True)
    Path("outputs/run_summary.md").write_text(text)
    print("\n" + text)
    print("stage timings (s):")
    for title, sec in timings:
        print(f"  {sec:7.1f}  {title}")
    print("\nwrote outputs/run_summary.md")


if __name__ == "__main__":
    main()