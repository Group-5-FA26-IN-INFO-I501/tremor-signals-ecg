"""Acceptance tests for src/tremor/modeling.py (brief: docs/briefs/004-modeling.md).

These tests are the definition of done. Do not edit them to make them pass; change the code.
They are skipped until src/tremor/modeling.py exists. Numbers come from FAKE synthetic data.
"""
import numpy as np
import pandas as pd
import pytest

modeling = pytest.importorskip("tremor.modeling")
from tremor.analysis_table import STANDARD_FEATURES, TREMOR_COLS  # noqa: E402
from tremor.synthetic import make_analysis_table  # noqa: E402


class FixedModel:
    """Stands in for a fitted model: returns the probabilities it was given."""

    def __init__(self, prob):
        self.prob = np.asarray(prob, dtype=float)

    def predict_proba(self, X):
        return np.column_stack([1 - self.prob, self.prob])


def test_constants():
    assert modeling.MODEL_NAMES == ["logistic_regression", "gradient_boosting"]
    assert modeling.SUMMARY_COLUMNS == ["feature_set", "model", "n_train", "n_test", "cv_auc_mean", "cv_auc_std",
                                        "test_auc", "accuracy", "sensitivity", "specificity", "precision"]


def test_get_xy_feature_sets():
    t = make_analysis_table(n_cases=10)
    X, y, groups = modeling.get_xy(t, "standard")
    assert list(X.columns) == STANDARD_FEATURES
    X2, _, _ = modeling.get_xy(t, "standard_plus_tremor")
    assert list(X2.columns) == STANDARD_FEATURES + TREMOR_COLS
    assert set(y.unique()) == {0, 1} and len(y) == len(t)
    assert (groups == t["match_group"]).all()
    with pytest.raises(ValueError):
        modeling.get_xy(t, "everything")


def test_make_models_are_untrained_sklearn_models():
    models = modeling.make_models(random_state=0)
    assert list(models) == modeling.MODEL_NAMES
    for m in models.values():
        assert hasattr(m, "fit") and hasattr(m, "predict_proba")


def test_holdout_keeps_patients_and_match_groups_apart():
    t = make_analysis_table(n_cases=40)
    train, test = modeling.holdout_split(t, test_size=0.25, random_state=0)
    assert len(train) + len(test) == len(t)
    assert not set(train["subject_id"]) & set(test["subject_id"])
    assert not set(train["match_group"]) & set(test["match_group"])
    assert 0.15 < len(test) / len(t) < 0.35


def test_evaluate_known_numbers():
    y = pd.Series([0, 0, 1, 1])
    out = modeling.evaluate(FixedModel([0.1, 0.6, 0.4, 0.9]), pd.DataFrame({"x": [0, 0, 0, 0]}), y)
    assert out["accuracy"] == pytest.approx(0.5)
    assert out["sensitivity"] == pytest.approx(0.5)
    assert out["specificity"] == pytest.approx(0.5)
    assert out["precision"] == pytest.approx(0.5)
    assert out["auc"] == pytest.approx(0.75)
    assert out["fpr"][0] == 0 and out["tpr"][-1] == 1
    np.testing.assert_allclose(out["prob"], [0.1, 0.6, 0.4, 0.9])


def test_evaluate_threshold_and_empty_denominator():
    y = pd.Series([0, 0, 1, 1])
    out = modeling.evaluate(FixedModel([0.1, 0.2, 0.3, 0.4]), pd.DataFrame({"x": [0] * 4}), y, threshold=0.5)
    assert out["sensitivity"] == 0.0 and out["specificity"] == 1.0
    assert np.isnan(out["precision"])  # no positive predictions: precision is undefined, not an error


def test_cross_validated_auc_returns_one_value_per_fold():
    t = make_analysis_table(n_cases=40, tremor_effect=2.0)
    X, y, g = modeling.get_xy(t, "standard_plus_tremor")
    aucs = modeling.cross_validated_auc(modeling.make_models()["logistic_regression"], X, y, g, n_splits=5)
    assert len(aucs) == 5
    assert np.nanmean(aucs) > 0.7


def test_run_comparison_outputs():
    summary, roc, cal = modeling.run_comparison(make_analysis_table(n_cases=80, tremor_effect=2.0, seed=0))
    assert list(summary.columns) == modeling.SUMMARY_COLUMNS
    assert len(summary) == 4  # 2 feature sets x 2 models
    assert set(zip(summary["feature_set"], summary["model"])) == {
        (fs, m) for fs in ["standard", "standard_plus_tremor"] for m in modeling.MODEL_NAMES}
    assert list(roc.columns) == ["feature_set", "model", "fpr", "tpr", "auc"]
    assert list(cal.columns) == ["feature_set", "model", "prob_pred", "prob_true"]
    assert roc["fpr"].between(0, 1).all() and cal["prob_true"].between(0, 1).all()
    p = summary.pivot(index="model", columns="feature_set", values="test_auc")
    # On the synthetic data the tremor features carry the signal, so adding them must help clearly.
    assert (p["standard_plus_tremor"] - p["standard"] > 0.15).all()
    assert (p["standard_plus_tremor"] > 0.8).all()


def test_main_writes_three_csv_files(tmp_path):
    assert modeling.main(["--synthetic", "--out", str(tmp_path)]) == 0
    assert sorted(p.name for p in tmp_path.glob("*.csv")) == ["calibration.csv", "roc.csv", "summary.csv"]


def test_main_without_synthetic_refuses():
    assert modeling.main([]) == 2
