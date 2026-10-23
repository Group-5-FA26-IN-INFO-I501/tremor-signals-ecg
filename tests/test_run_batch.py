import pandas as pd
import pytest

from tremor import run_batch as rb

RECS = pd.DataFrame({"study_id": [3, 1, 2, 4], "path": [f"files/p1/p10/s{i}/{i}" for i in [3, 1, 2, 4]]})
FEATS = {"I": {"band_power": 1.0, "rel_band_power": 0.1, "peak_freq_hz": 5.0}, "II": {"band_power": 2.0, "rel_band_power": 0.2, "peak_freq_hz": 6.0}}


def no_sleep(_):
    pass


def test_pending_skips_done_and_orders():
    out = rb.pending(RECS, [1, 3])
    assert list(out["study_id"]) == [2, 4]


def test_chunked_sizes():
    assert [len(c) for c in rb.chunked(RECS, 3)] == [3, 1]


def test_retries_then_succeeds():
    calls = []

    def flaky(path, root):
        calls.append(path)
        if len(calls) < 3:
            raise OSError("timeout")
        return FEATS

    assert rb.extract_with_retries("p", "root", flaky, retries=2, wait=1, sleep=no_sleep) == FEATS
    assert len(calls) == 3


def test_retries_exhausted_raises_and_empty_counts_as_failure():
    with pytest.raises(OSError):
        rb.extract_with_retries("p", "root", lambda p, r: (_ for _ in ()).throw(OSError("x")), 1, 0, no_sleep)
    with pytest.raises(ValueError):
        rb.extract_with_retries("p", "root", lambda p, r: {}, 0, 0, no_sleep)


def test_process_chunk_collects_rows_and_failures():
    def extract(path, root):
        if path.endswith("/2"):
            raise OSError("bad record")
        return FEATS

    df, failures = rb.process_chunk(RECS, "root", extract, workers=3, retries=0, sleep=no_sleep)
    assert sorted(df["study_id"].unique()) == [1, 3, 4] and len(df) == 6
    assert failures == [(2, "OSError: bad record")]
    assert set(df.columns) == {"study_id", "lead", "band_power", "rel_band_power", "peak_freq_hz"}


def test_failures_log_has_header_once(tmp_path):
    p = tmp_path / "f.csv"
    rb.log_failures([(1, "a")], p)
    rb.log_failures([(2, "b")], p)
    rb.log_failures([], p)
    assert p.read_text().splitlines() == ["study_id,error", "1,a", "2,b"]


def test_fetch_features_splits_path(monkeypatch):
    seen = {}
    monkeypatch.setattr(rb, "record_features", lambda name, pn_dir: seen.update(name=name, pn_dir=pn_dir) or FEATS)
    rb.fetch_features("files/p1000/p10000032/s40689238/40689238", "mimic-iv-ecg/1.0")
    assert seen == {"name": "40689238", "pn_dir": "mimic-iv-ecg/1.0/files/p1000/p10000032/s40689238"}
