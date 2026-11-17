import numpy as np
import pandas as pd

from tremor.cohort import drop_missing_sex, match_controls


def _ecgs():
    return pd.DataFrame(
        {
            "subject_id": [1, 2, 3, 4, 5],
            "study_id": [11, 12, 13, 14, 15],
            "gender": ["M", None, np.nan, "", "F"],
            "age": [70, 70, 70, 70, 70],
        }
    )


def test_drop_missing_sex_removes_none_nan_and_blank():
    out = drop_missing_sex(_ecgs())
    assert list(out.subject_id) == [1, 5]


def test_drop_missing_sex_keeps_everything_when_sex_is_known():
    df = _ecgs().assign(gender=["M", "F", "M", "F", "M"])
    assert len(drop_missing_sex(df)) == 5


def test_case_without_sex_is_not_left_in_cohort_unmatched():
    ecg = drop_missing_sex(_ecgs())
    cases = ecg[ecg.subject_id.isin({1, 2})]   # patient 2 has no sex and must not appear
    pool = ecg[~ecg.subject_id.isin({1, 2})]
    out = match_controls(cases, pool)
    assert 2 not in set(out.subject_id)
    assert out.gender.notna().all()
