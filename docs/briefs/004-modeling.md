---
title: Train and evaluate the two models on two feature sets
context: AGENTS.md, docs/ANALYSIS_TABLE.md, docs/MODELING_PLAN.md, src/tremor/analysis_table.py, src/tremor/synthetic.py, tests/test_modeling.py
writes: src/tremor/modeling.py
---
# Task
Create `src/tremor/modeling.py`. It answers the project's main question: does adding the waveform tremor features
to the standard ECG features improve discrimination between Parkinson's cases and matched controls? It trains two
models (logistic regression and gradient boosting) on two feature sets (`standard` and `standard_plus_tremor`, see
`FEATURE_SETS` in `analysis_table.py`) and evaluates them on a held-out test set.

The file `tests/test_modeling.py` already exists and is the definition of done: every test in it must pass.
Do not create or change any other file.

# The one rule that matters most: keep patients apart
No patient may be in both the training data and the test data, and a case and its matched controls must stay
together. Every split in this module is grouped by `match_group` (each patient belongs to exactly one match group).

# Imports and constants (module level, exactly these names)
```python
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
```

# Functions (exact signatures)

## `get_xy(table, feature_set: str) -> tuple[pd.DataFrame, pd.Series, pd.Series]`
Call `validate_analysis_table(table)`. Return `X = table[feature_columns(feature_set)]` as float,
`y = table["label"]` as int, `groups = table["match_group"]`. An unknown feature set raises `ValueError`
(`feature_columns` already does this).

## `make_models(random_state: int = 0) -> dict`
Return a new, untrained model for each name, in this order:
- `"logistic_regression"`: `make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
  LogisticRegression(max_iter=1000, random_state=random_state))`
- `"gradient_boosting"`: `HistGradientBoostingClassifier(random_state=random_state)` (it handles missing values
  itself, so no imputer).
The imputer and scaler are inside the pipeline so they are fitted on training data only.

## `holdout_split(table, test_size: float = 0.25, random_state: int = 0) -> tuple[pd.DataFrame, pd.DataFrame]`
Use `GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)` with
`groups=table["match_group"]`. Return `(train, test)` with reset indexes. Before returning, check that no
`subject_id` and no `match_group` appears in both; if one does, raise `AssertionError`.

## `cross_validated_auc(model, X, y, groups, n_splits: int = 5, random_state: int = 0) -> list[float]`
1. `k = min(n_splits, number of distinct groups)`. If `k < 2`, raise `ValueError`.
2. `StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=random_state)`; loop over `cv.split(X, y, groups)`.
3. For each fold: if the validation part has only one class, append NaN. Otherwise fit `clone(model)` on the
   training part and append `roc_auc_score(y_val, predicted_probability_of_class_1)`.
4. Return the list (one value per fold).

## `evaluate(model, X_test, y_test, threshold: float = 0.5) -> dict`
`model` is already fitted. `prob = model.predict_proba(X_test)[:, 1]`; predicted class is 1 when `prob >= threshold`.
Count TP, TN, FP, FN and return a dict with exactly these keys:
- `accuracy = (TP + TN) / n`, `sensitivity = TP / (TP + FN)`, `specificity = TN / (TN + FP)`,
  `precision = TP / (TP + FP)`. If a denominator is 0, the value is NaN (never raise).
- `auc = roc_auc_score(y_test, prob)`
- `fpr`, `tpr` from `roc_curve(y_test, prob)` (numpy arrays), and `prob` (numpy array).

## `run_comparison(table, random_state: int = 0, n_splits: int = 5, test_size: float = 0.25)`
Returns three DataFrames `(summary, roc, calibration)`.
1. `train, test = holdout_split(table, test_size, random_state)` once, so every model sees the same split.
2. For each feature set in `FEATURE_SETS` (in order), and each model from `make_models(random_state)` (in order):
   - `cv = cross_validated_auc(model, X_train, y_train, groups_train, n_splits, random_state)`
   - fit `clone(model)` on the full training set and `ev = evaluate(fitted, X_test, y_test)`
   - summary row: `feature_set, model, n_train, n_test, cv_auc_mean = np.nanmean(cv), cv_auc_std = np.nanstd(cv),
     test_auc = ev["auc"], accuracy, sensitivity, specificity, precision`
   - roc rows: one per point of `ev["fpr"]`, `ev["tpr"]` with columns `feature_set, model, fpr, tpr, auc`
   - calibration rows: `prob_true, prob_pred = calibration_curve(y_test, ev["prob"], n_bins=5,
     strategy="quantile")`; one row per bin with columns `feature_set, model, prob_pred, prob_true`
3. `summary` columns are exactly `SUMMARY_COLUMNS`; `roc` columns `["feature_set", "model", "fpr", "tpr", "auc"]`;
   `calibration` columns `["feature_set", "model", "prob_pred", "prob_true"]`.

## `main(argv: list[str] | None = None) -> int`
Command line, run as `python -m tremor.modeling --synthetic`. `argparse` with `parse_args(argv)`:
- `--synthetic` (flag), `--out` (default `"reports/results"`).
- Without `--synthetic`: print "Only --synthetic is available until the credentialed data is loaded." and
  return 2.
- With it: `run_comparison(make_analysis_table())`, create the folder, write `summary.csv`, `roc.csv`,
  `calibration.csv` (`index=False`), print the summary table, return 0.
End the file with `if __name__ == "__main__": sys.exit(main())`.

# Constraints
- scikit-learn, pandas, numpy only. No deep learning libraries. Type hints and docstrings. No em dashes.
- Synthetic results are fake. Do not describe them as findings anywhere.
