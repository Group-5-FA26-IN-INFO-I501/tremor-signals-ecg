"""Acceptance test for reading cohort waveforms from a local copy (brief 011).

Writes a synthetic multi-lead WFDB record to a temp folder and reads it back through
local_record_features, so no network and no real data are needed.
"""
from pathlib import Path

import numpy as np
import pytest

wfdb = pytest.importorskip("wfdb")
from tremor.features import local_record_features, record_features  # noqa: E402

LEADS = ["I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"]
REL_PATH = "files/p1000/p10000001/s50000001/50000001"


def _write_record(root: Path, rel_path: str, tremor_lead: str = "II", tremor_hz: float = 5.0) -> None:
    fs, secs = 500, 10
    t = np.arange(fs * secs) / fs
    beats = np.sin(2 * np.pi * 1.25 * t) ** 15          # periodic QRS-like spikes for R-peak detection
    rng = np.random.default_rng(0)
    sig = np.column_stack([beats + 0.02 * rng.standard_normal(t.size) for _ in range(len(LEADS))])
    sig[:, LEADS.index(tremor_lead)] += 0.05 * np.sin(2 * np.pi * tremor_hz * t)
    d, name = (root / rel_path).parent, (root / rel_path).name
    d.mkdir(parents=True, exist_ok=True)
    wfdb.wrsamp(name, fs=fs, units=["mV"] * len(LEADS), sig_name=LEADS, p_signal=sig, write_dir=str(d))


def test_local_record_features_reads_every_lead(tmp_path):
    _write_record(tmp_path, REL_PATH)
    feats = local_record_features(str(tmp_path), REL_PATH)
    assert set(feats) == set(LEADS)
    for values in feats.values():
        assert set(values) == {"band_power", "rel_band_power", "peak_freq_hz"}


def test_tremor_lead_has_more_band_power(tmp_path):
    _write_record(tmp_path, REL_PATH, tremor_lead="II")
    feats = local_record_features(str(tmp_path), REL_PATH)
    assert feats["II"]["band_power"] > feats["I"]["band_power"]
    assert feats["II"]["band_power"] > feats["V6"]["band_power"]


def test_matches_direct_record_features(tmp_path):
    _write_record(tmp_path, REL_PATH)
    local = local_record_features(str(tmp_path), REL_PATH)
    direct = record_features(str(tmp_path / REL_PATH))
    assert local["II"]["band_power"] == direct["II"]["band_power"]


def test_missing_record_raises(tmp_path):
    with pytest.raises(Exception):
        local_record_features(str(tmp_path), "files/does/not/exist/0000")
