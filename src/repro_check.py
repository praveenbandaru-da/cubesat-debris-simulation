"""Re-run the pipeline stages twice and check that the outputs are reproducible.

Same machine: the two runs must be byte-identical (SHA-256).
Shipped copy: numeric columns must agree within a tolerance, because another
operating system differs in line endings and in the last floating-point digits.
"""
import hashlib
import io
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

STAGES = ["ingest.py", "screening.py", "cubesat.py", "proximity.py",
          "make_playback.py", "make_context.py"]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run_stages():
    for s in STAGES:
        subprocess.run([sys.executable, str(Path("src") / s)], check=True, capture_output=True)


def tracked_files():
    cfg = yaml.safe_load(open("config/scenario.yaml"))
    alt = int(cfg["cubesat"]["altitude_km"])
    top = int(pd.read_csv("outputs/close_approach_report.csv")["norad_id"].iloc[0])
    return [
        "data/processed/cleaned.csv",
        "data/processed/shortlist.csv",
        f"outputs/cubesat_states_alt{alt}.csv",
        "outputs/close_approach_report.csv",
        "outputs/full_run_states.csv",
        f"outputs/telemetry/telemetry_{top}.csv",
        "outputs/blender_playback.csv",
        "outputs/blender_context.csv",
    ]


def close_to_shipped(path, shipped_bytes, atol=0.01):
    """True if numeric columns agree within atol (column units), None if no shipped copy."""
    if shipped_bytes is None:
        return None
    try:
        a = pd.read_csv(io.BytesIO(shipped_bytes))
        b = pd.read_csv(path)
    except Exception:
        return None
    if a.shape != b.shape:
        return False
    num = a.select_dtypes("number").columns
    return bool(np.allclose(a[num].values, b[num].values, atol=atol, equal_nan=True))


def check(write_report=True):
    if not Path("outputs/close_approach_report.csv").exists():
        run_stages()
    files = tracked_files()
    shipped = {f: (Path(f).read_bytes() if Path(f).exists() else None) for f in files}

    run_stages()
    first = {f: sha(f) for f in files}
    run_stages()
    second = {f: sha(f) for f in files}

    lines = [f"Reproducibility check, {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
             f"Stages run twice: {', '.join(STAGES)}", "",
             "file | SHA-256 run 2 (first 16) | run 1 = run 2 | within 0.01 of shipped copy",
             "---|---|---|---"]
    ok = True
    for f in files:
        same = first[f] == second[f]
        ok &= same
        near = close_to_shipped(f, shipped[f])
        near_txt = "n/a" if near is None else ("YES" if near else "NO")
        lines.append(f"{f} | {second[f][:16]} | {'YES' if same else 'NO'} | {near_txt}")
    lines += ["", "RESULT: " + ("two runs on this machine are byte-identical" if ok else "MISMATCH BETWEEN RUNS")]
    text = "\n".join(lines) + "\n"
    if write_report:
        Path("outputs/reproducibility_report.txt").write_text(text)
    return ok, text


if __name__ == "__main__":
    ok, text = check()
    print(text)
    sys.exit(0 if ok else 1)
