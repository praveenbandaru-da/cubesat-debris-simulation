import sys
sys.path.insert(0, "src")
from pathlib import Path

from ingest import dedupe_records, read_tle_file


def test_dedupe_keeps_newest_epoch():
    recs = [
        {"norad_id": 1, "epoch_utc": "2026-12-01T00:00:00+00:00", "source_group": "a"},
        {"norad_id": 1, "epoch_utc": "2026-12-05T00:00:00+00:00", "source_group": "b"},
        {"norad_id": 2, "epoch_utc": "2026-12-02T00:00:00+00:00", "source_group": "a"},
    ]
    out = dedupe_records(recs)
    assert [r["norad_id"] for r in out] == [1, 2]
    assert out[0]["source_group"] == "b"


def test_read_tle_file_rejects_bad_record(tmp_path):
    lines = [l.rstrip() for l in Path("data/raw/iridium-33-debris.tle").read_text().splitlines() if l.strip()]
    good = lines[0:3]
    name, l1, l2 = lines[3:6]
    bad_l1 = l1[:68] + str((int(l1[68]) + 1) % 10)
    p = tmp_path / "mix.tle"
    p.write_text("\n".join(good + [name, bad_l1, l2]) + "\n")
    ok, rej = read_tle_file(p, "test")
    assert len(ok) == 1 and len(rej) == 1
    assert rej[0]["reason"] == "bad_checksum"