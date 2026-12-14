import sys
sys.path.insert(0, "src")
from pathlib import Path
from ingest import parse_record
from screening import screen
import pandas as pd


def _first_record():
    lines = [l.rstrip() for l in Path("data/raw/iridium-33-debris.tle").read_text().splitlines() if l.strip()]
    return lines[0], lines[1], lines[2]


def test_valid_record_accepted():
    name, l1, l2 = _first_record()
    rec, reason = parse_record(name, l1, l2, "test")
    assert rec is not None and reason is None


def test_bad_checksum_rejected():
    name, l1, l2 = _first_record()
    bad = l1[:68] + str((int(l1[68]) + 1) % 10)
    rec, reason = parse_record(name, bad, l2, "test")
    assert rec is None and reason == "bad_checksum"


def test_bad_length_rejected():
    name, l1, l2 = _first_record()
    rec, reason = parse_record(name, l1[:-1], l2, "test")
    assert rec is None and reason == "bad_length"


def test_screening_keeps_overlap_drops_disjoint():
    df = pd.DataFrame({
        "perigee_km": [7100.0, 8500.0],
        "apogee_km":  [7200.0, 8600.0],
    })
    kept, dropped = screen(df, 7178.137, 7178.137, 50.0)
    assert len(kept) == 1 and len(dropped) == 1
    assert kept.iloc[0]["perigee_km"] == 7100.0


def test_screening_margin_boundary():
    df = pd.DataFrame({"perigee_km": [7000.0, 7000.0], "apogee_km": [7120.0, 7130.0]})
    kept, dropped = screen(df, 7178.137, 7178.137, 50.0)
    assert list(kept["apogee_km"]) == [7130.0]
    assert list(dropped["apogee_km"]) == [7120.0]