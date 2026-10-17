import numpy as np
import pandas as pd
import pytest

from tremor.tabular import assemble, derive_features, flag_reports

REPORT_COLS = [f"report_{i}" for i in range(18)]


def _row(**kw):
    base = {"study_id": 1, "subject_id": 10, "rr_interval": 1000, "p_onset": 100, "p_end": 200,
            "qrs_onset": 250, "qrs_end": 340, "t_end": 650, "p_axis": 30, "qrs_axis": -30, "t_axis": 40}
    base.update(kw)
    return pd.DataFrame([base])


def test_known_values():
    out = derive_features(_row(), unit_ms=1.0).iloc[0]
    assert out["heart_rate_bpm"] == pytest.approx(60)
    assert out["pr_ms"] == pytest.approx(150)
    assert out["p_duration_ms"] == pytest.approx(100)
    assert out["qrs_ms"] == pytest.approx(90)
    assert out["qt_ms"] == pytest.approx(400)
    assert out["qtc_bazett_ms"] == pytest.approx(400)


def test_unit_ms_two():
    # rr 1000 * 2 = 2000 ms -> 30 bpm; pr 300, p 200, qrs 180 double.
    # qt doubles to 800 ms, above the plausible max of 700, so qt is NaN. qtc is derived from the raw
    # qt and is 800 / sqrt(2) = 565.69, which is inside its own range, so it is kept.
    out = derive_features(_row(), unit_ms=2.0).iloc[0]
    assert out["heart_rate_bpm"] == pytest.approx(30)
    assert out["pr_ms"] == pytest.approx(300)
    assert out["p_duration_ms"] == pytest.approx(200)
    assert out["qrs_ms"] == pytest.approx(180)
    assert np.isnan(out["qt_ms"])
    assert out["qtc_bazett_ms"] == pytest.approx(800 / np.sqrt(2))
    # a shorter T end keeps qt plausible: qt = 300 * 2 = 600, qtc = 600 / sqrt(2) = 424.26
    out = derive_features(_row(t_end=550), unit_ms=2.0).iloc[0]
    assert out["qt_ms"] == pytest.approx(600)
    assert out["qtc_bazett_ms"] == pytest.approx(600 / np.sqrt(2))


@pytest.mark.parametrize("bad", [0, -5, np.nan])
def test_bad_rr_gives_nan(bad):
    out = derive_features(_row(rr_interval=bad)).iloc[0]
    assert np.isnan(out["heart_rate_bpm"])
    assert np.isnan(out["qtc_bazett_ms"])


def test_missing_and_implausible_give_nan():
    out = derive_features(_row(p_onset=np.nan, qrs_end=10000)).iloc[0]
    assert np.isnan(out["pr_ms"])
    assert np.isnan(out["p_duration_ms"])
    assert np.isnan(out["qrs_ms"])


def test_axis_range():
    out = derive_features(_row(p_axis=400, qrs_axis=-30)).iloc[0]
    assert np.isnan(out["p_axis"])
    assert out["qrs_axis"] == -30


def test_input_unchanged():
    df = _row()
    before = df.copy()
    derive_features(df)
    pd.testing.assert_frame_equal(df, before)


def test_flag_reports():
    df = pd.DataFrame({"study_id": [1, 2, 3], "subject_id": [10, 20, 30]})
    for c in REPORT_COLS:
        df[c] = pd.Series([None] * 3, dtype=object)
    df.loc[0, "report_3"] = "Pacemaker rhythm"
    df.loc[1, "report_0"] = "Atrial fibrillation"
    out = flag_reports(df)
    assert out["flag_pacemaker"].tolist() == [True, False, False]
    assert out["flag_atrial_fibrillation"].tolist() == [False, True, False]
    assert not out["flag_prolonged_qt"].any()


def _assemble_inputs():
    feats = derive_features(pd.concat([_row(study_id=1, subject_id=10), _row(study_id=2, subject_id=20)],
                                      ignore_index=True))
    cohort = pd.DataFrame({"subject_id": [10, 20], "study_id": [1, 2], "label": [1, 0], "match_group": [5, 5]})
    context = pd.DataFrame({"study_id": [1, 2], "gender": ["M", "F"], "age": [70, 65]})
    return feats, cohort, context


def test_assemble():
    X, y, groups = assemble(*_assemble_inputs())
    assert X.index.equals(y.index) and X.index.equals(groups.index)
    for col in ("subject_id", "study_id", "label", "match_group"):
        assert col not in X.columns
    assert X["sex_male"].tolist() == [1, 0]
    assert X["age"].tolist() == [70, 65]
    assert y.tolist() == [1, 0]
    assert groups.tolist() == [10, 20]


def test_assemble_duplicate_subject_raises():
    feats, cohort, context = _assemble_inputs()
    feats.loc[1, "subject_id"] = 10
    with pytest.raises(ValueError):
        assemble(feats, cohort, context)
