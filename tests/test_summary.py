"""Tests for tremor.summary: Table 1 and the CONSORT-style flow. Synthetic data only."""
import numpy as np
import pandas as pd
import pytest

from tremor.summary import flow_table, table1


def _df():
    return pd.DataFrame({
        "label": [1, 1, 1, 1, 0, 0, 0, 0, 0, 0],
        "age": [60, 70, 70, 80, 50, 60, 70, 70, 80, 90],
        "gender": ["M", "F", "M", "M", "M", "F", "F", "M", "F", "F"],
    })


def test_flow_table_counts_and_removed():
    out = flow_table([("Candidate ECGs", 1000), ("After exclusions", 900), ("Matched cohort", 400)])
    assert list(out.columns) == ["step", "n", "removed"]
    assert out["step"].tolist() == ["Candidate ECGs", "After exclusions", "Matched cohort"]
    assert out["n"].tolist() == [1000, 900, 400]
    assert out["removed"].tolist() == [0, 100, 500]


def test_flow_table_allows_equal_counts():
    out = flow_table([("a", 10), ("b", 10)])
    assert out["removed"].tolist() == [0, 0]


def test_flow_table_rejects_bad_input():
    with pytest.raises(ValueError):
        flow_table([])
    with pytest.raises(ValueError):
        flow_table([("a", 10), ("b", 11)])  # a later step cannot be larger
    with pytest.raises(ValueError):
        flow_table([("a", -1)])


def test_table1_layout_and_n_row():
    out = table1(_df(), continuous=["age"], categorical=["gender"])
    assert list(out.columns) == ["variable", "level", "controls", "cases", "missing", "smd"]
    assert out["variable"].tolist() == ["N", "age", "gender", "gender"]
    assert out["level"].tolist() == ["", "", "F", "M"]
    n_row = out.iloc[0]
    assert n_row["controls"] == "6" and n_row["cases"] == "4"
    assert np.isnan(n_row["smd"])


def test_table1_continuous_is_median_and_quartiles():
    out = table1(_df(), continuous=["age"])
    age = out[out["variable"] == "age"].iloc[0]
    assert age["cases"] == "70.0 [67.5, 72.5]"
    assert age["controls"] == "70.0 [62.5, 77.5]"
    assert age["missing"] == 0
    assert age["smd"] == pytest.approx(0.0, abs=1e-9)


def test_table1_categorical_counts_and_percent_within_group():
    out = table1(_df(), categorical=["gender"])
    m = out[(out["variable"] == "gender") & (out["level"] == "M")].iloc[0]
    f = out[(out["variable"] == "gender") & (out["level"] == "F")].iloc[0]
    assert m["cases"] == "3 (75.0%)" and m["controls"] == "2 (33.3%)"
    assert f["cases"] == "1 (25.0%)" and f["controls"] == "4 (66.7%)"
    assert m["smd"] == pytest.approx(0.9206, abs=1e-3)
    assert f["smd"] == pytest.approx(0.9206, abs=1e-3)


def test_table1_smd_for_continuous_uses_pooled_sd_and_is_absolute():
    df = pd.DataFrame({"label": [1, 1, 1, 0, 0, 0], "x": [2.0, 4.0, 6.0, 1.0, 3.0, 5.0]})
    assert table1(df, continuous=["x"]).iloc[1]["smd"] == pytest.approx(0.5)
    flipped = df.assign(label=1 - df["label"])
    assert table1(flipped, continuous=["x"]).iloc[1]["smd"] == pytest.approx(0.5)


def test_table1_missing_values_are_counted_and_ignored():
    df = _df()
    df.loc[4, "age"] = np.nan  # a control
    out = table1(df, continuous=["age"])
    age = out[out["variable"] == "age"].iloc[0]
    assert age["missing"] == 1
    assert age["controls"] == "70.0 [70.0, 80.0]"  # median/quartiles of 60, 70, 70, 80, 90
    assert age["cases"] == "70.0 [67.5, 72.5]"
    n_row = out.iloc[0]
    assert n_row["controls"] == "6"  # N counts rows, missing or not


def test_table1_group_with_no_values_shows_na_and_missing_is_an_integer_column():
    df = _df()
    df.loc[df["label"] == 1, "age"] = np.nan  # every case is missing age
    df.loc[df["label"] == 1, "gender"] = np.nan
    out = table1(df, continuous=["age"], categorical=["gender"])
    age = out[out["variable"] == "age"].iloc[0]
    assert age["cases"] == "NA" and age["controls"] == "70.0 [62.5, 77.5]"
    assert age["missing"] == 4 and pd.api.types.is_integer_dtype(out["missing"])
    assert np.isnan(age["smd"])
    gender = out[out["variable"] == "gender"]
    assert (gender["cases"] == "NA").all()
    assert np.isnan(gender["smd"]).all()


def test_table1_smd_is_nan_when_a_group_has_under_two_values():
    df = pd.DataFrame({"label": [1, 0, 0, 0], "x": [5.0, 1.0, 2.0, 3.0]})
    assert np.isnan(table1(df, continuous=["x"]).iloc[1]["smd"])


def test_table1_validates_inputs():
    with pytest.raises(ValueError):
        table1(_df().drop(columns="label"), continuous=["age"])
    with pytest.raises(ValueError):
        table1(_df().assign(label=[2] * 10), continuous=["age"])
    with pytest.raises(ValueError):
        table1(_df(), continuous=["not_a_column"])
    with pytest.raises(ValueError):
        table1(_df().assign(label=1), continuous=["age"])  # needs both groups
