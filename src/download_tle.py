"""Download the CelesTrak debris groups listed in config/scenario.yaml into data/raw.

The download is a one-time snapshot: existing files are kept so results stay
reproducible. Use --force only when you deliberately want a new dataset.
"""
import argparse
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml

URL = "https://celestrak.org/NORAD/elements/gp.php?GROUP={group}&FORMAT=tle"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(group, timeout=60):
    req = urllib.request.Request(URL.format(group=group),
                                 headers={"User-Agent": "cubesat-debris-prototype"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    text = data.decode("utf-8", errors="replace")
    lines = [l for l in text.splitlines() if l.strip()]
    if len(lines) < 3 or not any(l.startswith("1 ") for l in lines):
        raise RuntimeError(f"{group}: response is not TLE data: {text[:80]!r}")
    return data


def count_records(path):
    return sum(1 for l in path.read_text().splitlines() if l.startswith("1 ") and len(l.rstrip()) == 69)


def main(cfg_path="config/scenario.yaml", force=False):
    cfg = yaml.safe_load(open(cfg_path))["ingest"]
    raw = Path(cfg["raw_dir"])
    raw.mkdir(parents=True, exist_ok=True)
    manifest_path = raw / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"files": {}}

    for g in cfg["groups"]:
        dest = raw / f"{g}.tle"
        entry = manifest["files"].setdefault(
            g, {"url": URL.format(group=g), "downloaded_utc": "unknown (pre-existing file)"})
        if dest.exists() and not force:
            print(f"{g}: frozen snapshot present, not downloading")
        else:
            dest.write_bytes(fetch(g))
            entry["downloaded_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            print(f"{g}: downloaded")
        entry["records"] = count_records(dest)
        entry["sha256"] = sha256(dest)
        print(f"   records: {entry['records']}   sha256: {entry['sha256'][:16]}...")

    manifest_path.write_text(json.dumps(manifest, indent=2))
    print(f"wrote {manifest_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-download and replace the frozen snapshot")
    main(force=ap.parse_args().force)