"""Uncertainty, feature importance and sensitivity checks for the models.

``modeling.py`` reports one AUC per model. This module adds the four checks the
report needs: a bootstrap confidence interval for each AUC
(``bootstrap_auc_ci``), a paired bootstrap test of whether adding the tremor
features improves AUC (``paired_auc_difference``), which features the models
relied on (``permutation_importance_table`` and ``logistic_coefficients``), and
whether the result holds in sensible subsets of the cohort
(``sensitivity_subsets``).

Run on the fake analysis table with:

    python -m tremor.model_checks --synthetic

Numbers from synthetic data are fake and must never be reported as findings.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_auc_score

SENSITIVITY_SUBSETS = ["all", "no_atrial_fibrillation", "all_eight_leads"]


def _resampled_indexes(labels: np.ndarray, n_resamples: int,
                       rng: np.random.Generator) -> list[np.ndarray]:
    """Row indexes for each bootstrap resample that contains both classes.

    Each resample draws ``len(labels)`` rows with replacement. A resample with
    only one class is skipped because AUC is undefined there.
    """
    n = labels.size
    indexes = []
    for _ in range(n_resamples):
        idx = rng.integers(0, n, size=n)
        if np.unique(labels[idx]).size < 2:
            continue
        indexes.append(idx)
    return indexes


def _percentile_interval(values: np.ndarray, confidence: float) -> tuple[float, float]:
    """Percentile bootstrap interval of the given values."""
    alpha = 1.0 - confidence
    low, high = np.percentile(values, [100.0 * alpha / 2.0, 100.0 * (1.0 - alpha / 2.0)])
    return float(low), float(high)


def bootstrap_auc_ci(y: np.ndarray | pd.Series, prob: np.ndarray | pd.Series,
                     n_resamples: int = 2000, confidence: float = 0.95,
                     seed: int = 0) -> dict:
    """Bootstrap percentile confidence interval for one model's AUC.

    Resamples rows with replacement, skipping draws that contain a single class.
    Returns the AUC on all rows, the interval bounds and the number of resamples
    that were usable. The same inputs and seed give the same result.
    """
    labels = np.asarray(y, dtype=int)
    probabilities = np.asarray(prob, dtype=float)
    rng = np.random.default_rng(seed)
    indexes = _resampled_indexes(labels, n_resamples, rng)
    if not indexes:
        raise ValueError("no bootstrap resample contained both classes")
    values = np.asarray([roc_auc_score(labels[idx], probabilities[idx]) for idx in indexes])
    low, high = _percentile_interval(values, confidence)
    return {
        "auc": float(roc_auc_score(labels, probabilities)),
        "ci_low": low,
        "ci_high": high,
        "n_resamples_used": int(values.size),
    }


def paired_auc_difference(y: np.ndarray | pd.Series, prob_a: np.ndarray | pd.Series,
                          prob_b: np.ndarray | pd.Series, n_resamples: int = 2000,
                          confidence: float = 0.95, seed: int = 0) -> dict:
    """Paired bootstrap comparison of two models on the same rows.

    Model A is the baseline (standard features) and model B adds the tremor
    features. Each resample uses the same rows for both models, and the stored
    statistic is ``d = AUC_b - AUC_a``. The p value is the approximate two-sided
    bootstrap share of resamples whose difference is at or across zero.
    """
    labels = np.asarray(y, dtype=int)
    probabilities_a = np.asarray(prob_a, dtype=float)
    probabilities_b = np.asarray(prob_b, dtype=float)
    rng = np.random.default_rng(seed)
    indexes = _resampled_indexes(labels, n_resamples, rng)
    if not indexes:
        raise ValueError("no bootstrap resample contained both classes")
    differences = np.asarray([
        roc_auc_score(labels[idx], probabilities_b[idx])
        - roc_auc_score(labels[idx], probabilities_a[idx])
        for idx in indexes
    ])
    low, high = _percentile_interval(differences, confidence)
    auc_a = float(roc_auc_score(labels, probabilities_a))
    auc_b = float(roc_auc_score(labels, probabilities_b))
    p_value = min(1.0, 2.0 * min(float(np.mean(differences <= 0.0)),
                                 float(np.mean(differences >= 0.0))))
    return {
        "auc_a": auc_a,
        "auc_b": auc_b,
        "difference": auc_b - auc_a,
        "ci_low": low,
        "ci_high": high,
        "p_value": p_value,
        "n_resamples_used": int(differences.size),
    }


def permutation_importance_table(model: Any, X: pd.DataFrame, y: np.ndarray | pd.Series,
                                 n_repeats: int = 20, seed: int = 0) -> pd.DataFrame:
    """Permutation importance of each feature for a fitted model's ROC AUC.

    Features are sorted from most to least important and the index is reset.
    """
    result = permutation_importance(model, X, y, scoring="roc_auc", n_repeats=n_repeats,
                                    random_state=seed)
    table = pd.DataFrame({
        "feature": list(X.columns),
        "importance_mean": result.importances_mean,
        "importance_std": result.importances_std,
    })
    return table.sort_values("importance_mean", ascending=False).reset_index(drop=True)


def logistic_coefficients(model: Any, feature_names: list[str]) -> pd.DataFrame:
    """Coefficients of a fitted logistic regression pipeline.

    The last pipeline step must be a fitted ``LogisticRegression``, so the
    coefficients are on the standardized scale. ``odds_ratio_per_sd`` is
    ``exp(coefficient)``, the odds ratio for a one standard deviation increase.
    Rows are sorted by the absolute coefficient from largest to smallest.
    """
    last_step = model[-1]
    if not hasattr(last_step, "coef_"):
        raise ValueError("the last pipeline step has no coef_; fit a LogisticRegression")
    coefficients = np.asarray(last_step.coef_, dtype=float)
    if coefficients.ndim > 1:
        if coefficients.shape[0] != 1:
            raise ValueError("coefficients are not for a single binary outcome")
        coefficients = coefficients[0]
    names = list(feature_names)
    if len(names) != coefficients.size:
        raise ValueError(f"got {len(names)} feature names for {coefficients.size} coefficients")
    table = pd.DataFrame({
        "feature": names,
        "coefficient": coefficients,
        "odds_ratio_per_sd": np.exp(coefficients),
    })
    order = table["coefficient"].abs().sort_values(ascending=False).index
    return table.loc[order].reset_index(drop=True)


def sensitivity_subsets(table: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Cohort subsets for the sensitivity analysis, each with a reset index.

    ``no_atrial_fibrillation`` drops rows flagged for atrial fibrillation, because
    an irregular heartbeat disturbs the tremor measurement. ``all_eight_leads``
    keeps rows whose tremor summaries used all eight independent leads.
    """
    frames = {
        "all": table,
        "no_atrial_fibrillation": table.loc[table["flag_atrial_fibrillation"].eq(False)],
        "all_eight_leads": table.loc[table["tremor_n_leads"] == 8],
    }
    return {name: frames[name].reset_index(drop=True) for name in SENSITIVITY_SUBSETS}


def main(argv: list[str] | None = None) -> int:
    """Write the uncertainty, importance, coefficient and sensitivity tables.

    Only the fake analysis table is available here. Real data runs through
    ``tremor.run_analysis``.
    """
    parser = argparse.ArgumentParser(description="Uncertainty, importance and sensitivity checks.")
    parser.add_argument("--synthetic", action="store_true", help="use the fake analysis table")
    parser.add_argument("--out", default="reports/results", help="folder for the CSV files")
    parser.add_argument("--n-resamples", type=int, default=2000, help="bootstrap resamples")
    args = parser.parse_args(argv)
    if not args.synthetic:
        print("Only --synthetic is available here. Real data runs through tremor.run_analysis.")
        return 2

    from sklearn.base import clone
    from tremor import modeling
    from tremor.analysis_table import FEATURE_SETS
    from tremor.synthetic import make_analysis_table

    table = make_analysis_table()
    train, test = modeling.holdout_split(table)
    models = modeling.make_models()
    fitted_models = {}
    probabilities = {}
    test_inputs = {}
    auc_ci_rows = []
    for feature_set in FEATURE_SETS:
        X_train, y_train, _ = modeling.get_xy(train, feature_set)
        X_test, y_test, _ = modeling.get_xy(test, feature_set)
        test_inputs[feature_set] = (X_test, y_test)
        for model_name, model in models.items():
            fitted = clone(model).fit(X_train, y_train)
            prob = np.asarray(fitted.predict_proba(X_test))[:, 1]
            fitted_models[(feature_set, model_name)] = fitted
            probabilities[(feature_set, model_name)] = prob
            row = {"feature_set": feature_set, "model": model_name}
            row.update(bootstrap_auc_ci(y_test, prob, n_resamples=args.n_resamples))
            auc_ci_rows.append(row)

    X_test_plus, y_test_plus = test_inputs["standard_plus_tremor"]
    difference_rows = []
    for model_name in models:
        row = {"model": model_name}
        row.update(paired_auc_difference(
            y_test_plus,
            probabilities[("standard", model_name)],
            probabilities[("standard_plus_tremor", model_name)],
            n_resamples=args.n_resamples,
        ))
        difference_rows.append(row)

    importance_rows = []
    for model_name in models:
        importance = permutation_importance_table(
            fitted_models[("standard_plus_tremor", model_name)], X_test_plus, y_test_plus)
        importance["model"] = model_name
        importance_rows.append(importance)
    importance = pd.concat(importance_rows, ignore_index=True)

    coefficients = logistic_coefficients(
        fitted_models[("standard_plus_tremor", "logistic_regression")],
        list(X_test_plus.columns),
    )

    sensitivity_rows = []
    for subset_name, subset in sensitivity_subsets(table).items():
        summary = modeling.run_comparison(subset)[0]
        summary["subset"] = subset_name
        sensitivity_rows.append(summary)
    sensitivity = pd.concat(sensitivity_rows, ignore_index=True)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    frames = {
        "auc_ci.csv": pd.DataFrame(auc_ci_rows),
        "auc_difference.csv": pd.DataFrame(difference_rows),
        "permutation_importance.csv": importance,
        "lr_coefficients.csv": coefficients,
        "sensitivity.csv": sensitivity,
    }
    for name, frame in frames.items():
        path = out_dir / name
        frame.to_csv(path, index=False)
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
