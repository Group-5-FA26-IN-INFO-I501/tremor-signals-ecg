"""Acceptance tests for src/tremor/distribution.py (brief: docs/briefs/009-distribution.md).

These tests are the definition of done. Do not edit them to make them pass; change the code.
They are skipped until src/tremor/distribution.py exists.
"""
import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats as st

distribution = pytest.importorskip("tremor.distribution")
from tremor.analysis_table import ECG_FEATURE_COLS, TREMOR_COLS  # noqa: E402
from tremor.synthetic import make_analysis_table  # noqa: E402

STATS = ["mean", "sd", "p05", "p95", "skewness", "excess_kurtosis"]


def two_groups(case_values, control_values, column="x"):
    return pd.DataFrame({"label": [1] * len(case_values) + [0] * len(control_values),
                         column: list(case_values) + list(control_values)})


def test_constants():
    assert distribution.DISTRIBUTION_VARIABLES == ["age"] + ECG_FEATURE_COLS + TREMOR_COLS
    assert distribution.GROUPS == [(0, "control"), (1, "case")]
    assert distribution.MIN_N == 11 and distribution.SKEW_THRESHOLD == 1.0
    assert distribution.OUTPUT_COLUMNS == ["variable", "group", "n", "mean", "sd", "p05", "p95", "skewness",
                                           "excess_kurtosis", "skewed"]


def test_group_values_coerces_and_drops_missing():
    t = pd.DataFrame({"label": [1, 1, 1, 0, 0], "x": ["1.5", None, "bad", 4, np.nan]})
    case = distribution.group_values(t, "x", 1)
    assert list(case) == [1.5] and case.dtype == float
    assert list(distribution.group_values(t, "x", 0)) == [4.0]


def test_describe_values_matches_numpy_and_scipy():
    rng = np.random.default_rng(1)
    v = pd.Series(rng.normal(100, 15, 40))
    d = distribution.describe_values(v)
    assert set(d) == {"n", "mean", "sd", "p05", "p95", "skewness", "excess_kurtosis", "skewed"}
    assert d["n"] == 40
    assert d["mean"] == pytest.approx(v.mean())
    assert d["sd"] == pytest.approx(np.std(v, ddof=1))
    assert d["p05"] == pytest.approx(v.quantile(0.05)) and d["p95"] == pytest.approx(v.quantile(0.95))
    assert d["skewness"] == pytest.approx(st.skew(v, bias=False))
    assert d["excess_kurtosis"] == pytest.approx(st.kurtosis(v, fisher=True, bias=False))


def test_small_groups_report_n_only():
    for n in (0, 1, 10):
        d = distribution.describe_values(pd.Series(np.arange(n, dtype=float)))
        assert d["n"] == n
        assert all(math.isnan(d[k]) for k in STATS)
        assert d["skewed"] is False
    d = distribution.describe_values(pd.Series(np.arange(11, dtype=float)))
    assert not math.isnan(d["mean"])


def test_constant_values_have_no_shape():
    d = distribution.describe_values(pd.Series([5.0] * 20))
    assert d["mean"] == 5.0 and d["sd"] == 0.0 and d["p05"] == 5.0 and d["p95"] == 5.0
    assert math.isnan(d["skewness"]) and math.isnan(d["excess_kurtosis"])
    assert d["skewed"] is False


def test_skewed_flag():
    rng = np.random.default_rng(2)
    assert distribution.describe_values(pd.Series(rng.lognormal(0, 1, 200)))["skewed"] is True
    assert distribution.describe_values(pd.Series(-rng.lognormal(0, 1, 200)))["skewed"] is True   # left skew too
    assert distribution.describe_values(pd.Series(rng.normal(0, 1, 200)))["skewed"] is False


def test_summary_shape_order_and_types():
    rng = np.random.default_rng(3)
    t = two_groups(rng.normal(0, 1, 15), rng.normal(0, 1, 30))
    t["y"] = rng.normal(5, 1, len(t))
    out = distribution.distribution_summary(t, ["y", "x"])
    assert list(out.columns) == distribution.OUTPUT_COLUMNS
    assert list(out["variable"]) == ["y", "y", "x", "x"]
    assert list(out["group"]) == ["control", "case", "control", "case"]
    assert list(out["n"]) == [30, 15, 30, 15]
    assert out["n"].dtype.kind == "i" and out["skewed"].dtype == bool


def test_summary_groups_are_kept_apart():
    t = two_groups([10.0] * 5 + [12.0] * 10, [1.0] * 10 + [3.0] * 10)
    out = distribution.distribution_summary(t, ["x"]).set_index("group")
    assert out.loc["case", "mean"] == pytest.approx(34 / 3)
    assert out.loc["control", "mean"] == pytest.approx(2.0)


def test_never_reports_min_or_max():
    out = distribution.distribution_summary(make_analysis_table(), ["age"])
    assert not any("min" in c or "max" in c for c in out.columns)


def test_run_all_on_synthetic_table():
    out = distribution.run_all(make_analysis_table())
    assert list(out) == ["distribution"]
    d = out["distribution"]
    assert len(d) == 2 * len(distribution.DISTRIBUTION_VARIABLES)
    skewed = d.loc[d["skewed"], "variable"]
    assert "tremor_band_power_median" in set(skewed)          # power features are right-skewed by design
    assert not set(skewed) & ({"age"} | set(ECG_FEATURE_COLS))
    bad = make_analysis_table().drop(columns=["age"])
    with pytest.raises(ValueError):
        distribution.run_all(bad)


def test_main(tmp_path, capsys):
    assert distribution.main([]) == 2
    assert distribution.main(["--synthetic", "--out", str(tmp_path)]) == 0
    written = pd.read_csv(tmp_path / "distribution.csv")
    assert list(written.columns) == distribution.OUTPUT_COLUMNS
    assert "distribution.csv" in capsys.readouterr().out
