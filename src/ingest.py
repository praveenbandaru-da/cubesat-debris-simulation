import csv
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml
from orbit_utils import RE_KM, semi_major_axis, perigee_apogee_radius


def checksum_ok(line):
    total = 0
    for ch in line[:68]:
        if ch.isdigit():
            total += int(ch)
        elif ch == "-":
            total += 1
    return line[68].isdigit() and total % 10 == int(line[68])


def parse_epoch(l1):
    yy = int(l1[18:20])
    year = 2000 + yy if yy < 57 else 1900 + yy
    day = float(l1[20:32])
    return datetime(year, 1, 1, tzinfo=timezone.utc) + timedelta(days=day - 1.0)


def parse_record(name, l1, l2, group):
    """Return (record_dict, None) or (None, reject_reason)."""
    if len(l1) != 69 or len(l2) != 69:
        return None, "bad_length"
    if l1[0] != "1" or l2[0] != "2":
        return None, "bad_line_number"
    if not (checksum_ok(l1) and checksum_ok(l2)):
        return None, "bad_checksum"
    if l1[2:7] != l2[2:7]:
        return None, "catalog_mismatch"
    try:
        epoch = parse_epoch(l1)
        inc = float(l2[8:16])
        raan = float(l2[17:25])
        ecc = float("0." + l2[26:33].strip())
        argp = float(l2[34:42])
        ma = float(l2[43:51])
        n = float(l2[52:63])
        norad = int(l1[2:7])
    except ValueError:
        return None, "parse_error"
    if not (0.0 <= ecc < 1.0 and n > 0.0 and 0.0 <= inc <= 180.0):
        return None, "out_of_range"

    a = semi_major_axis(n)
    rp, ra = perigee_apogee_radius(a, ecc)
    return {
        "norad_id": norad, "name": name, "source_group": group,
        "epoch_utc": epoch.isoformat(),
        "inclination_deg": inc, "raan_deg": raan, "ecc": ecc,
        "argp_deg": argp, "mean_anomaly_deg": ma, "mean_motion_rev_day": n,
        "a_km": round(a, 3), "perigee_km": round(rp, 3), "apogee_km": round(ra, 3),
        "perigee_alt_km": round(rp - RE_KM, 3), "apogee_alt_km": round(ra - RE_KM, 3),
        "line1": l1, "line2": l2,
    }, None


def read_tle_file(path, group):
    lines = [l.rstrip() for l in path.read_text().splitlines() if l.strip()]
    good, rejects = [], []
    i = 0
    while i < len(lines) - 1:
        if lines[i].startswith("1 ") and lines[i + 1].startswith("2 "):
            name, l1, l2 = "UNKNOWN", lines[i], lines[i + 1]
            i += 2
        elif i + 2 < len(lines) and lines[i + 1].startswith("1 ") and lines[i + 2].startswith("2 "):
            name, l1, l2 = lines[i].strip(), lines[i + 1], lines[i + 2]
            i += 3
        else:
            rejects.append({"source_group": group, "norad_id": "", "reason": "unpaired_line", "text": lines[i]})
            i += 1
            continue
        rec, reason = parse_record(name, l1, l2, group)
        if rec:
            good.append(rec)
        else:
            rejects.append({"source_group": group, "norad_id": l1[2:7], "reason": reason, "text": l1})
    return good, rejects


def dedupe_records(records):
    """Keep one record per NORAD ID: the one with the newest epoch."""
    best = {}
    for r in records:
        k = r["norad_id"]
        if k not in best or r["epoch_utc"] > best[k]["epoch_utc"]:
            best[k] = r
    return sorted(best.values(), key=lambda r: r["norad_id"])


def write_csv(path, rows, fields):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main(cfg_path="config/scenario.yaml"):
    cfg = yaml.safe_load(open(cfg_path))["ingest"]
    raw, out = Path(cfg["raw_dir"]), Path(cfg["processed_dir"])
    out.mkdir(parents=True, exist_ok=True)

    all_good, all_rej = [], []
    print("--- per file ---")
    for g in cfg["groups"]:
        good, rej = read_tle_file(raw / f"{g}.tle", g)
        print(f"{g}: valid={len(good)} rejected={len(rej)}")
        all_good += good
        all_rej += rej

    cleaned = dedupe_records(all_good)
    dups = len(all_good) - len(cleaned)

    print("--- merged ---")
    print(f"valid before dedupe : {len(all_good)}")
    print(f"duplicates removed  : {dups}")
    print(f"rejected (invalid)  : {len(all_rej)}")
    print(f"cleaned unique total: {len(cleaned)}")

    write_csv(out / "cleaned.csv", cleaned, list(cleaned[0].keys()))
    if all_rej:
        write_csv(out / "rejected.csv", all_rej, ["source_group", "norad_id", "reason", "text"])
    print(f"wrote {out/'cleaned.csv'}")


if __name__ == "__main__":
    main()