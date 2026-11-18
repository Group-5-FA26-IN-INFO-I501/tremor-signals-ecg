"""Acceptance tests for src/tremor/effect_sizes.py (brief: docs/briefs/007-effect-sizes.md).

These tests are the definition of done. Do not edit them to make them pass; change the code.
They are skipped until src/tremor/effect_sizes.py exists.
"""
import math

import numpy as np
import pandas as pd
import pytest

es = pytest.importorskip("tremor.effect_sizes")
from tremor.analysis_table import TREMOR_COLS  # noqa: E402
from tremor.synthetic import make_analysis_table  # noqa: E402

TABLE_COLUMNS = ["variable", "case_n", "control_n", "case_median", "control_median", "median_difference",
                 "ci_low", "ci_high", "ci_excludes_zero"]


def test_constants():
    assert es.EFFECT_VARIABLES == TREMOR_COLS + ["qtc_bazett_ms", "heart_rate_bpm", "qrs_ms"]


def test_median_difference_ignores_missing():
    assert es.median_difference([1, 2, 3, np.nan], [10, 20]) == pytest.approx(2 - 15)
    assert math.isnan(es.median_difference([], [1, 2]))


def test_bootstrap_is_reproducible_and_ordered():
    rng = np.random.default_rng(1)
    a, b = rng.normal(1, 1, 80), rng.normal(0, 1, 120)
    lo, hi = es.bootstrap_median_difference(a, b, n_resamples=500, seed=3)
    assert (lo, hi) == es.bootstrap_median_difference(a, b, n_resamples=500, seed=3)
    assert lo < es.median_difference(a, b) < hi


def test_clear_shift_excludes_zero_and_no_shift_includes_it():
    rng = np.random.default_rng(2)
    lo, hi = es.bootstrap_median_difference(rng.normal(2, 1, 100), rng.normal(0, 1, 100), n_resamples=500)
    assert lo > 0
    lo, hi = es.bootstrap_median_difference(rng.normal(0, 1, 100), rng.normal(0, 1, 100), n_resamples=500)
    assert lo < 0 < hi


def test_wider_confidence_gives_wider_interval():
    rng = np.random.default_rng(4)
    a, b = rng.normal(0.5, 1, 60), rng.normal(0, 1, 60)
    lo90, hi90 = es.bootstrap_median_difference(a, b, n_resamples=800, confidence=0.90, seed=0)
    lo99, hi99 = es.bootstrap_median_difference(a, b, n_resamples=800, confidence=0.99, seed=0)
    assert lo99 <= lo90 and hi99 >= hi90


def test_too_few_values_gives_nan():
    lo, hi = es.bootstrap_median_difference([1.0], [1.0, 2.0, 3.0])
    assert math.isnan(lo) and math.isnan(hi)


def test_effect_size_table():
    t = make_analysis_table(n_cases=80, tremor_effect=2.0, seed=0)
    out = es.effect_size_table(t, n_resamples=300)
    assert list(out.columns) == TABLE_COLUMNS
    assert list(out["variable"]) == es.EFFECT_VARIABLES
    rel = out.set_index("variable").loc["tremor_rel_power_median"]
    assert rel["median_difference"] > 0 and rel["ci_excludes_zero"] == True  # noqa: E712
    assert rel["case_median"] - rel["control_median"] == pytest.approx(rel["median_difference"])
    assert out["ci_excludes_zero"].dtype == bool


def test_main_writes_csv(tmp_path):
    assert es.main(["--synthetic", "--out", str(tmp_path), "--n-resamples", "200"]) == 0
    assert (tmp_path / "effect_sizes.csv").exists()


def test_main_without_synthetic_refuses():
    assert es.main([]) == 2
