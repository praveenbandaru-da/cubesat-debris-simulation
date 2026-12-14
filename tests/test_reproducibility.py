import sys
sys.path.insert(0, "src")

from repro_check import check


def test_rerun_reproduces_all_outputs():
    ok, text = check(write_report=False)
    assert ok, text