"""Acceptance tests for src/tremor/tabular.py (brief: docs/briefs/001-tabular.md).

These tests are the definition of done. Do not edit them to make them pass; change the code.
They are skipped until src/tremor/tabular.py exists.
"""
import math

import numpy as np
import pandas as pd
import pytest

tabular = pytest.importorskip("tremor.tabular")
from tremor.analysis_table import DEMOGRAPHIC_COLS, ECG_FEATURE_COLS, FLAG_COLS, ID_COLS  # noqa: E402


def mm(**overrides):
    """One machine-measurement row with normal values (unit_ms = 1.0 means milliseconds)."""
    row = {"study_id": 1, "subject_id": 11, "rr_interval": 1000, "p_onset": 100, "p_end": 200,
           "qrs_onset": 250, "qrs_end": 340, "t_end": 650, "p_axis": 60, "qrs_axis": -30, "t_axis": 45}
    row.update(overrides)
    return pd.DataFrame([row])


def test_constants_exist():
    assert tabular.UNIT_MS == 1.0
    assert set(tabular.PLAUSIBLE) == {"heart_rate_bpm", "pr_ms", "p_duration_ms", "qrs_ms", "qt_ms", "qtc_bazett_ms"}
    assert set(tabular.REPORT_FLAGS) == {"pacemaker", "atrial_fibrillation", "bundle_branch_block",
                                        "prolonged_qt", "ventricular_hypertrophy"}


def test_normal_row_gives_expected_numbers():
    out = tabular.derive_features(mm())
    assert list(out.columns) == ["study_id", "subject_id"] + ECG_FEATURE_COLS
    r = out.iloc[0]
    assert r["heart_rate_bpm"] == pytest.approx(60.0)
    assert r["pr_ms"] == pytest.approx(150.0)
    assert r["p_duration_ms"] == pytest.approx(100.0)
    assert r["qrs_ms"] == pytest.approx(90.0)
    assert r["qt_ms"] == pytest.approx(400.0)
    assert r["qtc_bazett_ms"] == pytest.approx(400.0)
    assert (r["p_axis"], r["qrs_axis"], r["t_axis"]) == (60, -30, 45)


def test_qtc_uses_bazett_formula():
    r = tabular.derive_features(mm(rr_interval=800)).iloc[0]  # RR 0.8 s, QT 400 ms
    assert r["heart_rate_bpm"] == pytest.approx(75.0)
    assert r["qtc_bazett_ms"] == pytest.approx(400 / math.sqrt(0.8))


def test_unit_ms_scales_intervals():
    r = tabular.derive_features(mm(), unit_ms=2.0).iloc[0]
    assert r["heart_rate_bpm"] == pytest.approx(30.0)
    assert r["pr_ms"] == pytest.approx(300.0)
    assert r["p_duration_ms"] == pytest.approx(200.0)
    assert r["qrs_ms"] == pytest.approx(180.0)
    assert math.isnan(r["qt_ms"])  # 800 ms is outside the plausible range
    assert math.isnan(r["qtc_bazett_ms"])


def test_bad_values_become_nan_without_errors():
    rows = pd.concat([
        mm(study_id=1, rr_interval=0),            # zero RR: no heart rate, no QTc
        mm(study_id=2, qrs_end=200),              # QRS end before onset: negative duration
        mm(study_id=3, p_onset=np.nan),           # missing value
        mm(study_id=4, t_end=29999),              # placeholder-like huge value
        mm(study_id=5, qrs_axis=400),             # impossible axis
    ], ignore_index=True)
    out = tabular.derive_features(rows)
    assert math.isnan(out.loc[0, "heart_rate_bpm"]) and math.isnan(out.loc[0, "qtc_bazett_ms"])
    assert math.isnan(out.loc[1, "qrs_ms"])
    assert math.isnan(out.loc[2, "pr_ms"]) and math.isnan(out.loc[2, "p_duration_ms"])
    assert math.isnan(out.loc[3, "qt_ms"])
    assert math.isnan(out.loc[4, "qrs_axis"]) and out.loc[4, "t_axis"] == 45


def test_missing_input_column_is_treated_as_missing():
    out = tabular.derive_features(mm().drop(columns=["p_end"]))
    assert math.isnan(out.loc[0, "p_duration_ms"])
    assert out.loc[0, "pr_ms"] == pytest.approx(150.0)


def test_input_is_not_modified():
    df = mm()
    before = df.copy()
    tabular.derive_features(df)
    pd.testing.assert_frame_equal(df, before)


def test_report_flags():
    reports = pd.DataFrame([
        {"study_id": 1, "subject_id": 11, "report_0": "Atrial Fibrillation", "report_1": np.nan,
         "report_3": "Ventricular-paced rhythm"},
        {"study_id": 2, "subject_id": 22, "report_0": "Wandering atrial pacemaker", "report_1": "Prolonged QT",
         "report_3": np.nan},
        {"study_id": 3, "subject_id": 33, "report_0": "Sinus rhythm", "report_1": "Left bundle  branch block",
         "report_3": "LVH with secondary repolarization abnormality"},
    ])
    out = tabular.flag_reports(reports)
    assert list(out.columns) == ["study_id", "subject_id"] + FLAG_COLS
    assert out.loc[0, "flag_atrial_fibrillation"] and out.loc[0, "flag_pacemaker"]
    assert not out.loc[1, "flag_pacemaker"]  # a rhythm name, not a device
    assert out.loc[1, "flag_prolonged_qt"]
    assert out.loc[2, "flag_bundle_branch_block"]  # extra spaces are collapsed
    assert out.loc[2, "flag_ventricular_hypertrophy"]
    assert not out.loc[2, "flag_atrial_fibrillation"]
    assert out[FLAG_COLS].dtypes.eq(bool).all()

    # Lock the include and exclude phrases against the real prod report vocabulary:
    # each statement must raise only the flag named, and None must raise no flag.
    vocab = [
        ("ventricular-paced rhythm", "flag_pacemaker"),
        ("wandering atrial pacemaker", None),           # a rhythm, not a device
        ("atrial fibrillation with rapid ventricular response", "flag_atrial_fibrillation"),
        ("probable atrial fibrillation", "flag_atrial_fibrillation"),
        ("atrial flutter", None),                        # flutter is not fibrillation
        ("atrial flutter with 2:1 av block", None),
        ("incomplete rbbb", "flag_bundle_branch_block"),
        ("rbbb with left anterior fascicular block", "flag_bundle_branch_block"),
        ("incomplete left bundle branch block", "flag_bundle_branch_block"),
        ("prolonged qt interval", "flag_prolonged_qt"),
        ("long qtc interval", "flag_prolonged_qt"),
        ("short qt interval", None),                     # the opposite, must not flag
        ("left ventricular hypertrophy", "flag_ventricular_hypertrophy"),
        ("biventricular hypertrophy", "flag_ventricular_hypertrophy"),
        ("extensive st-t changes may be due to hypertrophy and/or ischemia", None),
    ]
    vrows = [{"study_id": i, "subject_id": 200 + i, "report_0": stmt} for i, (stmt, _) in enumerate(vocab)]
    vout = tabular.flag_reports(pd.DataFrame(vrows))
    for i, (stmt, expected) in enumerate(vocab):
        raised = {c for c in FLAG_COLS if vout.loc[i, c]}
        if expected is None:
            assert not raised, f"{stmt!r} should raise no flag, raised {raised}"
        else:
            assert raised == {expected}, f"{stmt!r} should raise only {expected}, raised {raised}"


def test_assemble_builds_the_tabular_part_of_the_analysis_table():
    cohort = pd.DataFrame({"subject_id": [11, 22], "study_id": [1, 2], "label": [1, 0], "match_group": [0, 0]})
    context = pd.DataFrame({"study_id": [1, 2], "gender": ["M", "F"], "age": [72, 70]})
    feats = tabular.derive_features(mm(study_id=1, subject_id=11))  # study 2 has no measurements
    flags = tabular.flag_reports(pd.DataFrame([{"study_id": 1, "subject_id": 11, "report_0": "Atrial fibrillation"}]))
    out = tabular.assemble(feats, flags, cohort, context)
    assert list(out.columns) == ID_COLS + DEMOGRAPHIC_COLS + ECG_FEATURE_COLS + FLAG_COLS
    assert len(out) == 2
    a = out.set_index("subject_id")
    assert a.loc[11, "sex_male"] == 1 and a.loc[22, "sex_male"] == 0
    assert a.loc[11, "pr_ms"] == pytest.approx(150.0)
    assert math.isnan(a.loc[22, "pr_ms"])          # kept, with missing features
    assert a.loc[11, "flag_atrial_fibrillation"] and not a.loc[22, "flag_atrial_fibrillation"]


def test_assemble_rejects_two_ecgs_for_one_patient():
    cohort = pd.DataFrame({"subject_id": [11, 11], "study_id": [1, 2], "label": [1, 1], "match_group": [0, 0]})
    context = pd.DataFrame({"study_id": [1, 2], "gender": ["M", "M"], "age": [72, 72]})
    feats = tabular.derive_features(pd.concat([mm(study_id=1), mm(study_id=2)], ignore_index=True))
    flags = tabular.flag_reports(feats[["study_id", "subject_id"]])
    with pytest.raises(ValueError):
        tabular.assemble(feats, flags, cohort, context)
