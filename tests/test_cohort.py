import numpy as np
import pandas as pd

from tremor.cohort import drop_unmatchable, match_controls


def _ecgs():
    return pd.DataFrame(
        {
            "subject_id": [1, 2, 3, 4, 5, 6, 7, 8],
            "study_id": [11, 12, 13, 14, 15, 16, 17, 18],
            "gender": ["M", None, np.nan, "", "F", "M", "F", None],
            "age": [70, 70, 70, 70, 70, None, np.nan, None],
        }
    )


def test_drop_unmatchable_removes_missing_sex_and_missing_age():
    out, counts = drop_unmatchable(_ecgs())
    assert list(out.subject_id) == [1, 5]
    assert counts == {"no_sex": 4, "no_age": 3}   # patient 8 lacks both and counts in both


def test_drop_unmatchable_keeps_everything_when_sex_and_age_are_known():
    df = _ecgs().assign(gender=["M", "F"] * 4, age=[60, 61, 62, 63, 64, 65, 66, 67])
    out, counts = drop_unmatchable(df)
    assert len(out) == 8
    assert counts == {"no_sex": 0, "no_age": 0}


def test_drop_unmatchable_keeps_age_zero():
    df = pd.DataFrame({"subject_id": [1], "study_id": [11], "gender": ["F"], "age": [0]})
    out, _ = drop_unmatchable(df)
    assert len(out) == 1


def test_unmatchable_case_is_not_left_in_cohort_without_controls():
    ecg, _ = drop_unmatchable(_ecgs())
    case_ids = {1, 2, 6}   # 2 has no sex, 6 has no age; neither may appear
    out = match_controls(ecg[ecg.subject_id.isin(case_ids)], ecg[~ecg.subject_id.isin(case_ids)])
    assert set(out.subject_id).isdisjoint({2, 6})
    assert out.gender.notna().all() and out.age.notna().all()
