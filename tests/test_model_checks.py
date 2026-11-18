"""Acceptance tests for src/tremor/model_checks.py (brief: docs/briefs/008-model-checks.md).

These tests are the definition of done. Do not edit them to make them pass; change the code.
They are skipped until src/tremor/model_checks.py exists.
"""
import numpy as np
import pandas as pd
import pytest

mc = pytest.importorskip("tremor.model_checks")
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from tremor.synthetic import make_analysis_table  # noqa: E402


def scores(n=300, seed=0):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 2, n)
    informative = np.clip(0.5 + 0.3 * (y - 0.5) + rng.normal(0, 0.15, n), 0, 1)
    random = rng.random(n)
    return y, random, informative


def informative_xy(seed=0):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 2, 400)
    X = pd.DataFrame({"signal": y * 2.0 + rng.normal(0, 1, 400), "noise1": rng.normal(0, 1, 400),
                      "noise2": rng.normal(0, 1, 400)})
    return X, pd.Series(y)


def test_constants():
    assert mc.SENSITIVITY_SUBSETS == ["all", "no_atrial_fibrillation", "all_eight_leads"]


def test_bootstrap_auc_ci():
    y, _, good = scores()
    out = mc.bootstrap_auc_ci(y, good, n_resamples=400, seed=1)
    assert set(out) == {"auc", "ci_low", "ci_high", "n_resamples_used"}
    assert out["ci_low"] < out["auc"] < out["ci_high"]
    assert out["auc"] > 0.8 and out["n_resamples_used"] == 400
    assert out == mc.bootstrap_auc_ci(y, good, n_resamples=400, seed=1)  # reproducible


def test_paired_auc_difference_detects_a_better_model():
    y, bad, good = scores()
    out = mc.paired_auc_difference(y, bad, good, n_resamples=400, seed=0)
    assert set(out) == {"auc_a", "auc_b", "difference", "ci_low", "ci_high", "p_value", "n_resamples_used"}
    assert out["difference"] == pytest.approx(out["auc_b"] - out["auc_a"])
    assert out["ci_low"] > 0 and out["p_value"] < 0.05


def test_paired_auc_difference_same_model_is_not_different():
    y, _, good = scores()
    out = mc.paired_auc_difference(y, good, good, n_resamples=200, seed=0)
    assert out["difference"] == 0 and out["ci_low"] == 0 and out["ci_high"] == 0
    assert out["p_value"] == 1.0


def test_one_class_resamples_are_skipped():
    y = np.array([0] * 19 + [1])
    out = mc.bootstrap_auc_ci(y, np.linspace(0, 1, 20), n_resamples=200, seed=0)
    assert 0 < out["n_resamples_used"] < 200


def test_permutation_importance_table_ranks_the_signal_first():
    X, y = informative_xy()
    model = LogisticRegression(max_iter=1000).fit(X, y)
    out = mc.permutation_importance_table(model, X, y, n_repeats=5, seed=0)
    assert list(out.columns) == ["feature", "importance_mean", "importance_std"]
    assert out.loc[0, "feature"] == "signal"
    assert out["importance_mean"].is_monotonic_decreasing


def test_logistic_coefficients():
    X, y = informative_xy()
    pipe = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(X, y)
    out = mc.logistic_coefficients(pipe, list(X.columns))
    assert list(out.columns) == ["feature", "coefficient", "odds_ratio_per_sd"]
    assert out.loc[0, "feature"] == "signal"
    np.testing.assert_allclose(out["odds_ratio_per_sd"], np.exp(out["coefficient"]))
    assert out["coefficient"].abs().is_monotonic_decreasing
    with pytest.raises(ValueError):
        mc.logistic_coefficients(pipe, ["only_one_name"])


def test_sensitivity_subsets():
    t = make_analysis_table(n_cases=40, seed=0)
    subs = mc.sensitivity_subsets(t)
    assert list(subs) == mc.SENSITIVITY_SUBSETS
    assert len(subs["all"]) == len(t)
    assert not subs["no_atrial_fibrillation"]["flag_atrial_fibrillation"].any()
    assert (subs["all_eight_leads"]["tremor_n_leads"] == 8).all()
    assert list(subs["all_eight_leads"].index) == list(range(len(subs["all_eight_leads"])))


def test_main_writes_results(tmp_path):
    pytest.importorskip("tremor.modeling")
    assert mc.main(["--synthetic", "--out", str(tmp_path), "--n-resamples", "100"]) == 0
    assert sorted(p.name for p in tmp_path.glob("*.csv")) == [
        "auc_ci.csv", "auc_difference.csv", "lr_coefficients.csv", "permutation_importance.csv", "sensitivity.csv"]


def test_main_without_synthetic_refuses():
    assert mc.main([]) == 2
