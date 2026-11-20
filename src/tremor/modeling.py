"""Train and evaluate models on the analysis table.

This module answers the project's main question: does adding the waveform tremor
features to the standard ECG features improve discrimination between Parkinson's
cases and matched controls? It compares logistic regression and gradient boosting
on the ``standard`` and ``standard_plus_tremor`` feature sets.

Every split is grouped by ``match_group``, so no patient or matched set can appear
in both training and test data. The imputer and scaler live inside the model
pipeline, so they learn from training data only.

Run on the fake analysis table with:

    python -m tremor.modeling --synthetic

Numbers from synthetic data are fake and must never be reported as findings.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import calibration_curve
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from tremor.analysis_table import FEATURE_SETS, feature_columns, validate_analysis_table

MODEL_NAMES = ["logistic_regression", "gradient_boosting"]
SUMMARY_COLUMNS = ["feature_set", "model", "n_train", "n_test", "cv_auc_mean", "cv_auc_std", "test_auc",
                   "accuracy", "sensitivity", "specificity", "precision"]


def _take(values, index) -> object:
    """Rows of a pandas object or numpy array by integer position."""
    if hasattr(values, "iloc"):
        return values.iloc[index]
    return values[index]


def _safe_divide(numerator: int, denominator: int) -> float:
    """Divide, returning NaN when the denominator is zero."""
    if denominator == 0:
        return float("nan")
    return numerator / denominator


def get_xy(table: pd.DataFrame, feature_set: str) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Return model inputs for one feature set: X as float, y as int, and match groups."""
    validate_analysis_table(table)
    X = table[feature_columns(feature_set)].astype(float)
    y = table["label"].astype(int)
    groups = table["match_group"]
    return X, y, groups


def make_models(random_state: int = 0) -> dict:
    """Return a new untrained model for each entry of MODEL_NAMES, in order.

    The imputer and scaler are inside the logistic regression pipeline so they are
    fitted on training data only. Gradient boosting handles missing values itself.
    """
    return {
        "logistic_regression": make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            LogisticRegression(max_iter=1000, random_state=random_state),
        ),
        "gradient_boosting": HistGradientBoostingClassifier(random_state=random_state),
    }


def holdout_split(table: pd.DataFrame, test_size: float = 0.25,
                  random_state: int = 0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split into train and test sets by match group, with reset indexes.

    Raises AssertionError if any subject_id or match_group appears in both parts.
    """
    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
    train_index, test_index = next(splitter.split(table, groups=table["match_group"]))
    train = table.iloc[train_index].reset_index(drop=True)
    test = table.iloc[test_index].reset_index(drop=True)
    shared_subjects = set(train["subject_id"]) & set(test["subject_id"])
    shared_groups = set(train["match_group"]) & set(test["match_group"])
    if shared_subjects or shared_groups:
        raise AssertionError("train and test sets share subjects or match groups")
    return train, test


def cross_validated_auc(model, X, y, groups, n_splits: int = 5,
                        random_state: int = 0) -> list[float]:
    """Grouped cross-validated AUC, one value per fold (NaN for a single-class fold)."""
    k = min(n_splits, int(np.unique(np.asarray(groups)).size))
    if k < 2:
        raise ValueError(f"need at least 2 distinct groups for cross-validation, found {k}")
    cv = StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=random_state)
    scores: list[float] = []
    for train_index, val_index in cv.split(X, y, groups):
        y_val = _take(y, val_index)
        if np.unique(np.asarray(y_val)).size < 2:
            scores.append(float("nan"))
            continue
        fitted = clone(model).fit(_take(X, train_index), _take(y, train_index))
        prob = fitted.predict_proba(_take(X, val_index))[:, 1]
        scores.append(float(roc_auc_score(y_val, prob)))
    return scores


def evaluate(model, X_test, y_test, threshold: float = 0.5) -> dict:
    """Evaluate a fitted model: AUC, threshold metrics, ROC points and probabilities.

    A metric with a zero denominator is NaN instead of an error.
    """
    prob = np.asarray(model.predict_proba(X_test))[:, 1]
    labels = np.asarray(y_test)
    predicted = (prob >= threshold).astype(int)
    true_positive = int(np.sum((predicted == 1) & (labels == 1)))
    true_negative = int(np.sum((predicted == 0) & (labels == 0)))
    false_positive = int(np.sum((predicted == 1) & (labels == 0)))
    false_negative = int(np.sum((predicted == 0) & (labels == 1)))
    fpr, tpr, _ = roc_curve(labels, prob)
    return {
        "accuracy": _safe_divide(true_positive + true_negative, labels.size),
        "sensitivity": _safe_divide(true_positive, true_positive + false_negative),
        "specificity": _safe_divide(true_negative, true_negative + false_positive),
        "precision": _safe_divide(true_positive, true_positive + false_positive),
        "auc": float(roc_auc_score(labels, prob)),
        "fpr": fpr,
        "tpr": tpr,
        "prob": prob,
    }


def run_comparison(table: pd.DataFrame, random_state: int = 0, n_splits: int = 5,
                   test_size: float = 0.25) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Compare both models on both feature sets using one shared grouped holdout.

    Returns (summary, roc, calibration) DataFrames. Numbers from synthetic data
    are fake and must never be reported as findings.
    """
    train, test = holdout_split(table, test_size=test_size, random_state=random_state)
    summary_rows = []
    roc_rows = []
    calibration_rows = []
    for feature_set in FEATURE_SETS:
        X_train, y_train, groups_train = get_xy(train, feature_set)
        X_test, y_test, _ = get_xy(test, feature_set)
        for model_name, model in make_models(random_state=random_state).items():
            cv = cross_validated_auc(model, X_train, y_train, groups_train,
                                     n_splits=n_splits, random_state=random_state)
            fitted = clone(model).fit(X_train, y_train)
            ev = evaluate(fitted, X_test, y_test)
            summary_rows.append({
                "feature_set": feature_set,
                "model": model_name,
                "n_train": len(train),
                "n_test": len(test),
                "cv_auc_mean": float(np.nanmean(cv)),
                "cv_auc_std": float(np.nanstd(cv)),
                "test_auc": ev["auc"],
                "accuracy": ev["accuracy"],
                "sensitivity": ev["sensitivity"],
                "specificity": ev["specificity"],
                "precision": ev["precision"],
            })
            for fpr, tpr in zip(ev["fpr"], ev["tpr"]):
                roc_rows.append({
                    "feature_set": feature_set,
                    "model": model_name,
                    "fpr": float(fpr),
                    "tpr": float(tpr),
                    "auc": ev["auc"],
                })
            prob_true, prob_pred = calibration_curve(y_test, ev["prob"], n_bins=5,
                                                     strategy="quantile")
            for pred, true in zip(prob_pred, prob_true):
                calibration_rows.append({
                    "feature_set": feature_set,
                    "model": model_name,
                    "prob_pred": float(pred),
                    "prob_true": float(true),
                })
    summary = pd.DataFrame(summary_rows, columns=SUMMARY_COLUMNS)
    roc = pd.DataFrame(roc_rows, columns=["feature_set", "model", "fpr", "tpr", "auc"])
    calibration = pd.DataFrame(calibration_rows,
                               columns=["feature_set", "model", "prob_pred", "prob_true"])
    return summary, roc, calibration


def main(argv: list[str] | None = None) -> int:
    """Command line entry point. With --synthetic, write three CSV files."""
    parser = argparse.ArgumentParser(description="Train and evaluate models on the analysis table.")
    parser.add_argument("--synthetic", action="store_true", help="use the fake analysis table")
    parser.add_argument("--out", default="reports/results", help="folder for the CSV files")
    args = parser.parse_args(argv)
    if not args.synthetic:
        print("Only --synthetic is available until the credentialed data is loaded.")
        return 2
    from tremor.synthetic import make_analysis_table

    summary, roc, calibration = run_comparison(make_analysis_table())
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    summary.to_csv(out_dir / "summary.csv", index=False)
    roc.to_csv(out_dir / "roc.csv", index=False)
    calibration.to_csv(out_dir / "calibration.csv", index=False)
    print(summary.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
