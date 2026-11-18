"""Acceptance tests for src/tremor/quality.py (brief: docs/briefs/006-quality.md).

These tests are the definition of done. Do not edit them to make them pass; change the code.
They are skipped until src/tremor/quality.py exists.
"""
import math

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("matplotlib")
quality = pytest.importorskip("tremor.quality")
from matplotlib.figure import Figure  # noqa: E402

from tremor.analysis_table import DEMOGRAPHIC_COLS, ECG_FEATURE_COLS, TREMOR_COLS  # noqa: E402
from tremor.synthetic import make_analysis_table  # noqa: E402

MISS_COLUMNS = ["variable", "control_n", "control_missing", "control_missing_pct",
                "case_n", "case_missing", "case_missing_pct"]


def tiny():
    return pd.DataFrame({"label": [1, 1, 0, 0, 0, 0], "x": [1.0, np.nan, 2.0, np.nan, np.nan, 3.0],
                         "tremor_n_leads": [8, 5, 8, 8, 0, 7]})


def test_constants():
    assert quality.CHECK_COLUMNS == DEMOGRAPHIC_COLS + ECG_FEATURE_COLS + TREMOR_COLS
    assert quality.SUPPRESS_BELOW == 11
    assert (quality.CASE_LABEL, quality.CONTROL_LABEL) == ("Parkinson's", "Control")


def test_missingness_by_group():
    out = quality.missingness_by_group(tiny(), ["x"])
    assert list(out.columns) == MISS_COLUMNS
    r = out.iloc[0]
    assert (r["control_n"], r["control_missing"], r["control_missing_pct"]) == (4, 2, 50.0)
    assert (r["case_n"], r["case_missing"], r["case_missing_pct"]) == (2, 1, 50.0)


def test_missingness_default_columns_on_synthetic():
    out = quality.missingness_by_group(make_analysis_table())
    assert list(out["variable"]) == quality.CHECK_COLUMNS


def test_lead_count_distribution_has_all_nine_rows():
    out = quality.lead_count_distribution(tiny())
    assert list(out.columns) == ["tremor_n_leads", "control_count", "case_count"]
    assert list(out["tremor_n_leads"]) == list(range(9))
    d = out.set_index("tremor_n_leads")
    assert d.loc[8, "control_count"] == 2 and d.loc[8, "case_count"] == 1
    assert d.loc[0, "control_count"] == 1 and d.loc[3, "case_count"] == 0


def test_suppress_small_counts():
    df = pd.DataFrame({"variable": ["a", "b", "c"], "control_count": [0, 5, 40], "control_pct": [0.0, 5.0, 40.0],
                       "case_missing": [10, 11, 3], "case_missing_pct": [10.0, 11.0, 3.0]})
    out = quality.suppress_small_counts(df, ["control_count", "case_missing"])
    assert list(out["control_count"]) == [0, "<11", 40]           # zero is not suppressed
    assert out["control_pct"].iloc[0] == 0.0 and math.isnan(out["control_pct"].iloc[1])
    assert list(out["case_missing"]) == ["<11", 11, "<11"]
    assert math.isnan(out["case_missing_pct"].iloc[0]) and out["case_missing_pct"].iloc[1] == 11.0
    assert df["control_count"].iloc[1] == 5  # input not modified


def test_suppress_threshold_is_a_parameter():
    df = pd.DataFrame({"n": [3, 4]})
    assert list(quality.suppress_small_counts(df, ["n"], threshold=4)["n"]) == ["<4", 4]


def test_plot_missingness():
    miss = quality.missingness_by_group(make_analysis_table(n_cases=10), ["age", "qrs_ms", "tremor_rel_power_median"])
    fig = quality.plot_missingness(miss)
    assert isinstance(fig, Figure)
    ax = fig.axes[0]
    assert len(ax.patches) == 6  # two bars per variable
    assert [t.get_text() for t in ax.get_yticklabels()] == ["age", "qrs_ms", "tremor_rel_power_median"]
    assert ax.get_xlim() == (0.0, 100.0)
    assert ax.get_xlabel() == "Missing (%)"


def test_main_writes_tables_and_figure(tmp_path):
    t, f = tmp_path / "tables", tmp_path / "figures"
    assert quality.main(["--synthetic", "--out-tables", str(t), "--out-figures", str(f)]) == 0
    assert sorted(p.name for p in t.glob("*.csv")) == ["lead_counts.csv", "missingness.csv"]
    assert (f / "missingness.png").exists()


def test_main_without_synthetic_refuses():
    assert quality.main([]) == 2
