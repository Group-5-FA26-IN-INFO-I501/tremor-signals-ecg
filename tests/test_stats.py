"""Acceptance tests for src/tremor/stats.py (brief: docs/briefs/002-stats.md).

These tests are the definition of done. Do not edit them to make them pass; change the code.
They are skipped until src/tremor/stats.py exists.
"""
import math

import numpy as np
import pandas as pd
import pytest

stats = pytest.importorskip("tremor.stats")
from tremor.analysis_table import ECG_FEATURE_COLS, FLAG_COLS, TREMOR_COLS  # noqa: E402
from tremor.synthetic import make_analysis_table  # noqa: E402

TINY = pd.DataFrame({"label": [1, 1, 1, 0, 0, 0], "x": [1, 2, 3, 4, 5, 6]})
SMALL_FLAGS = pd.DataFrame({"label": [1] * 10 + [0] * 30,
                            "f": [1] * 5 + [0] * 5 + [1] * 3 + [0] * 27})          # 50% vs 10%
LARGE_FLAGS = pd.DataFrame({"label": [1] * 100 + [0] * 300,
                            "f": [1] * 40 + [0] * 60 + [1] * 60 + [0] * 240})      # 40% vs 20%


def test_variable_lists():
    assert stats.CONTINUOUS_VARIABLES == ["age"] + ECG_FEATURE_COLS + TREMOR_COLS
    assert stats.CATEGORICAL_VARIABLES == ["sex_male"] + FLAG_COLS
    assert stats.ALPHA == 0.05


def test_adjust_pvalues_benjamini_hochberg():
    out = stats.adjust_pvalues([0.01, 0.04, 0.03, 0.2])
    np.testing.assert_allclose(out, [0.04, 0.16 / 3, 0.16 / 3, 0.2])
    out = stats.adjust_pvalues([0.01, np.nan, 0.04])
    assert out[0] == pytest.approx(0.02) and math.isnan(out[1]) and out[2] == pytest.approx(0.04)


def test_describe_continuous():
    r = stats.describe_continuous(TINY, ["x"]).iloc[0]
    assert r["variable"] == "x"
    assert (r["control_n"], r["control_median"], r["control_q1"], r["control_q3"]) == (3, 5.0, 4.5, 5.5)
    assert (r["case_n"], r["case_median"], r["case_q1"], r["case_q3"]) == (3, 2.0, 1.5, 2.5)


def test_describe_categorical():
    r = stats.describe_categorical(SMALL_FLAGS, ["f"]).iloc[0]
    assert (r["control_n"], r["control_count"], r["control_pct"]) == (30, 3, 10.0)
    assert (r["case_n"], r["case_count"], r["case_pct"]) == (10, 5, 50.0)


def test_compare_continuous_mann_whitney():
    r = stats.compare_continuous(TINY, ["x"]).iloc[0]
    assert r["u_statistic"] == 0.0
    assert r["p_value"] == pytest.approx(0.1)
    assert r["rank_biserial"] == pytest.approx(-1.0)   # every case value is below every control value
    assert r["p_adjusted"] == pytest.approx(0.1)
    assert r["significant"] == False  # noqa: E712
    # Welch t-test on the means, a supplementary check adjusted as its own family.
    # Means 2 vs 5, both variances 1: t = -3 / sqrt(1/3 + 1/3), Welch df = 4.
    assert r["mean_difference"] == pytest.approx(-3.0)
    assert r["t_statistic"] == pytest.approx(-3.6742346, rel=1e-6)
    assert r["t_p_value"] == pytest.approx(0.0213116, rel=1e-4)
    assert r["t_p_adjusted"] == pytest.approx(r["t_p_value"])
    assert r["t_significant"] == True  # noqa: E712
    assert list(stats.compare_continuous(TINY, ["x"]).columns) == [
        "variable", "case_n", "control_n", "u_statistic", "p_value", "rank_biserial", "p_adjusted",
        "significant", "mean_difference", "t_statistic", "t_p_value", "t_p_adjusted", "t_significant"]


def test_compare_continuous_too_few_values_gives_nan():
    t = pd.DataFrame({"label": [1, 0, 0, 0], "x": [1.0, 2.0, 3.0, 4.0]})
    r = stats.compare_continuous(t, ["x"]).iloc[0]
    assert math.isnan(r["p_value"]) and math.isnan(r["p_adjusted"]) and r["significant"] == False  # noqa: E712
    assert math.isnan(r["t_p_value"]) and math.isnan(r["t_p_adjusted"]) and r["t_significant"] == False  # noqa: E712


def test_compare_categorical_small_counts_use_fisher():
    r = stats.compare_categorical(SMALL_FLAGS, ["f"]).iloc[0]
    assert r["test"] == "fisher"
    assert (r["case_pct"], r["control_pct"]) == (50.0, 10.0)
    assert r["p_value"] == pytest.approx(0.0145390, rel=1e-4)
    assert r["odds_ratio"] == pytest.approx(9.0)
    assert r["significant"] == True  # noqa: E712


def test_compare_categorical_large_counts_use_chi_square():
    r = stats.compare_categorical(LARGE_FLAGS, ["f"]).iloc[0]
    assert r["test"] == "chi-square"
    assert r["p_value"] == pytest.approx(0.000110333, rel=1e-4)
    assert r["odds_ratio"] == pytest.approx(8 / 3)


def test_missing_values_are_ignored():
    t = TINY.copy()
    t.loc[0, "x"] = np.nan
    r = stats.describe_continuous(t, ["x"]).iloc[0]
    assert r["case_n"] == 2 and r["case_median"] == 2.5


def test_run_all_on_synthetic_table():
    out = stats.run_all(make_analysis_table())
    assert set(out) == {"describe_continuous", "describe_categorical", "compare_continuous", "compare_categorical"}
    assert list(out["compare_continuous"]["variable"]) == stats.CONTINUOUS_VARIABLES
    assert list(out["compare_categorical"]["variable"]) == stats.CATEGORICAL_VARIABLES


def test_main_writes_four_csv_files(tmp_path):
    assert stats.main(["--synthetic", "--out", str(tmp_path)]) == 0
    names = sorted(p.name for p in tmp_path.glob("*.csv"))
    assert names == ["compare_categorical.csv", "compare_continuous.csv",
                     "describe_categorical.csv", "describe_continuous.csv"]


def test_main_without_synthetic_refuses():
    assert stats.main([]) == 2
