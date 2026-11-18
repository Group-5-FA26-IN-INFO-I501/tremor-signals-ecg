"""Acceptance tests for src/tremor/waveform_summary.py (brief: docs/briefs/003-waveform-summary.md).

These tests are the definition of done. Do not edit them to make them pass; change the code.
They are skipped until src/tremor/waveform_summary.py exists.
"""
import math

import numpy as np
import pandas as pd
import pytest

ws = pytest.importorskip("tremor.waveform_summary")
from tremor.analysis_table import INDEPENDENT_LEADS, LEAD_ORDER, QUALITY_COLS, TREMOR_COLS  # noqa: E402

FS = 500


def full_study(study_id=1, rel=None, bp=None, pk=None):
    """12 leads; the 8 independent leads get the values given (or 0.01..0.08), the others get huge values
    that would wreck the medians if they were wrongly included."""
    rows = []
    for i, lead in enumerate(LEAD_ORDER):
        if lead in INDEPENDENT_LEADS:
            j = INDEPENDENT_LEADS.index(lead)
            rows.append({"study_id": study_id, "lead": lead,
                         "band_power": (bp or [0.001 * (k + 1) for k in range(8)])[j],
                         "rel_band_power": (rel or [0.01 * (k + 1) for k in range(8)])[j],
                         "peak_freq_hz": (pk or [4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0, 7.5])[j]})
        else:
            rows.append({"study_id": study_id, "lead": lead, "band_power": 999.0,
                         "rel_band_power": 0.99, "peak_freq_hz": 11.9})
    return pd.DataFrame(rows)


def test_constants():
    assert ws.MIN_LEADS == 6


def test_features_to_long_from_record_features_output():
    feats = {"I": {"band_power": 0.1, "rel_band_power": 0.2, "peak_freq_hz": 5.0},
             "II": {"band_power": 0.3, "rel_band_power": 0.4, "peak_freq_hz": 6.0}}
    out = ws.features_to_long(42, feats)
    assert list(out.columns) == ["study_id", "lead", "band_power", "rel_band_power", "peak_freq_hz"]
    assert list(out["lead"]) == ["I", "II"] and (out["study_id"] == 42).all()
    assert out.loc[1, "rel_band_power"] == 0.4


def test_summary_uses_only_the_eight_independent_leads():
    out = ws.summarize_leads(full_study())
    assert list(out.columns) == ["study_id"] + TREMOR_COLS + QUALITY_COLS
    r = out.iloc[0]
    assert r["tremor_n_leads"] == 8
    assert r["tremor_band_power_median"] == pytest.approx(0.0045)   # median of 0.001..0.008
    assert r["tremor_rel_power_median"] == pytest.approx(0.045)     # median of 0.01..0.08
    assert r["tremor_rel_power_max"] == pytest.approx(0.08)
    assert r["tremor_peak_freq_median"] == pytest.approx(5.75)


def test_unusable_leads_are_dropped_and_counted():
    d = full_study()
    d.loc[d["lead"] == "V1", "band_power"] = np.nan
    d.loc[d["lead"] == "V2", "rel_band_power"] = np.inf
    d.loc[d["lead"] == "V3", "band_power"] = -1.0
    r = ws.summarize_leads(d).iloc[0]
    assert r["tremor_n_leads"] == 5
    assert all(math.isnan(r[c]) for c in TREMOR_COLS)  # below MIN_LEADS -> no tremor features


def test_min_leads_threshold_is_a_parameter():
    d = full_study()
    d = d[~d["lead"].isin(["V1", "V2", "V3"])]
    r = ws.summarize_leads(d, min_leads=5).iloc[0]
    assert r["tremor_n_leads"] == 5 and not math.isnan(r["tremor_rel_power_median"])


def test_missing_peak_frequency_does_not_drop_the_lead():
    d = full_study()
    d.loc[d["lead"] == "I", "peak_freq_hz"] = np.nan
    r = ws.summarize_leads(d).iloc[0]
    assert r["tremor_n_leads"] == 8
    assert r["tremor_peak_freq_median"] == pytest.approx(6.0)  # median of 4.5..7.5


def test_one_row_per_study_sorted_and_no_usable_leads_kept():
    d = pd.concat([full_study(study_id=7), full_study(study_id=3),
                   pd.DataFrame([{"study_id": 5, "lead": "aVR", "band_power": 1.0,
                                  "rel_band_power": 0.5, "peak_freq_hz": 5.0}])], ignore_index=True)
    out = ws.summarize_leads(d)
    assert list(out["study_id"]) == [3, 5, 7]
    assert out.set_index("study_id").loc[5, "tremor_n_leads"] == 0
    assert out["tremor_n_leads"].dtype.kind == "i"


def test_duplicate_lead_raises():
    d = pd.concat([full_study(), full_study().iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError):
        ws.summarize_leads(d)


def test_end_to_end_with_the_existing_feature_code():
    from tremor.features import lead_features
    rng = np.random.default_rng(0)
    t = np.arange(10 * FS) / FS
    beat = sum(np.exp(-((t - b) ** 2) / (2 * 0.01**2)) for b in np.arange(0.5, 10, 0.9))
    sig = np.stack([beat + 0.01 * rng.standard_normal(len(t)) + 0.05 * np.sin(2 * np.pi * 5 * t)
                    for _ in LEAD_ORDER], axis=1)
    long_df = ws.features_to_long(1, lead_features(sig, FS, LEAD_ORDER))
    r = ws.summarize_leads(long_df).iloc[0]
    assert r["tremor_n_leads"] == 8
    assert abs(r["tremor_peak_freq_median"] - 5.0) < 0.5
