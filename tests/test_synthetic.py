import numpy as np
import pytest

from tremor.analysis_table import (
    ALL_COLUMNS,
    FEATURE_SETS,
    LEAD_ORDER,
    STANDARD_FEATURES,
    TREMOR_COLS,
    feature_columns,
    validate_analysis_table,
)
from tremor.synthetic import make_analysis_table, make_lead_table


def test_table_has_every_column_and_passes_validation():
    t = make_analysis_table()
    assert list(t.columns) == ALL_COLUMNS
    validate_analysis_table(t)


def test_matched_design_shape():
    t = make_analysis_table(n_cases=10, controls_per_case=3)
    assert len(t) == 40
    assert t["label"].sum() == 10
    assert t.groupby("match_group")["label"].sum().eq(1).all()  # one case per match group
    assert t.groupby("match_group")["sex_male"].nunique().eq(1).all()  # matched on sex


def test_seeded_and_fake_ids():
    a, b = make_analysis_table(seed=3), make_analysis_table(seed=3)
    assert a.equals(b)
    assert (a["subject_id"] >= 900_000_000).all() and (a["study_id"] >= 800_000_000).all()


def test_tremor_effect_raises_case_values():
    t = make_analysis_table(n_cases=200, tremor_effect=1.5, seed=1)
    med = t.groupby("label")["tremor_rel_power_median"].median()
    assert med[1] > med[0]


def test_few_leads_means_missing_tremor_features():
    t = make_analysis_table(seed=2)
    few = t["tremor_n_leads"] < 6
    assert few.any()
    assert t.loc[few, TREMOR_COLS].isna().all().all()


def test_lead_table_shape():
    t = make_analysis_table(n_cases=5)
    leads = make_lead_table(t)
    assert len(leads) == len(t) * 12
    assert set(leads["lead"]) == set(LEAD_ORDER)
    assert {"study_id", "label", "lead", "band_power", "rel_band_power", "peak_freq_hz"} <= set(leads.columns)


def test_feature_sets():
    assert feature_columns("standard") == STANDARD_FEATURES
    assert feature_columns("standard_plus_tremor") == STANDARD_FEATURES + TREMOR_COLS
    assert set(FEATURE_SETS) == {"standard", "standard_plus_tremor"}
    with pytest.raises(ValueError):
        feature_columns("everything")


def test_validation_catches_problems():
    t = make_analysis_table(n_cases=3)
    with pytest.raises(ValueError, match="missing columns"):
        validate_analysis_table(t.drop(columns=["age"]))
    bad = t.copy()
    bad.loc[0, "label"] = 2
    with pytest.raises(ValueError, match="label"):
        validate_analysis_table(bad)
    dup = t.copy()
    dup.loc[1, "subject_id"] = dup.loc[0, "subject_id"]
    with pytest.raises(ValueError, match="only once"):
        validate_analysis_table(dup)
    assert np.isfinite(t["age"]).all()
