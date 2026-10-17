---
title: Model definitions and grouped cross-validation
context: AGENTS.md, docs/MODELING_PLAN.md, src/tremor/tabular.py
writes: src/tremor/train.py, tests/test_train.py
---
# Task
Build `src/tremor/train.py`: the two models from the modeling plan and a leakage-safe, patient-level cross-validation
helper. You MUST return BOTH files, `src/tremor/train.py` first and `tests/test_train.py` second, each in its own FILE block.
Input comes from `tabular.assemble`: a numeric feature DataFrame `X` (may contain NaN), a 0/1 label Series `y`, and a
Series of group ids. Use `match_group` as the group id, so a case and its matched controls always stay in the same fold.
There is one ECG per patient, so this also keeps every patient in one fold.

# Interface
```python
from sklearn.pipeline import Pipeline

def make_models(seed: int = 0) -> dict[str, Pipeline]: ...
def grouped_folds(y: pd.Series, groups: pd.Series, n_splits: int = 5, seed: int = 0) -> list[tuple[np.ndarray, np.ndarray]]: ...
def out_of_fold_proba(model: Pipeline, X: pd.DataFrame, y: pd.Series, folds: list[tuple[np.ndarray, np.ndarray]]) -> np.ndarray: ...
```

# Behavior and edge cases
- `make_models(seed)` returns a dict with exactly two keys:
  - `"logreg"`: `Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler()), ("clf", LogisticRegression(penalty="l2", C=1.0, max_iter=1000, random_state=seed))])`
  - `"hgb"`: `Pipeline([("clf", HistGradientBoostingClassifier(random_state=seed))])` (it handles NaN natively)
  Imputation and scaling live inside the pipeline so they are fitted on training folds only (no leakage).
- `grouped_folds(y, groups, n_splits, seed)` returns a list of `(train_idx, test_idx)` positional index arrays from
  `StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)`. Positions refer to `y.to_numpy()`.
  Raise `ValueError` if `len(y) != len(groups)`. After building the folds, raise `ValueError` if any group id appears in
  both the train and test side of the same fold (this should never happen; it is a safety check).
- `out_of_fold_proba(model, X, y, folds)` returns a 1-D float array of length `len(y)`. For each fold: `sklearn.base.clone` the
  model, fit on the training rows, store `predict_proba(...)[:, 1]` for the test rows at their positions. Never fit on test rows.
  Use `X.iloc[...]` and `y.iloc[...]`. Raise `ValueError` if the folds do not cover every row exactly once.
- Pure functions, no database, no network, no file output.

# Tests (tests/test_train.py; small synthetic data built with numpy and pandas, fixed seeds)
Use a helper that builds 60 rows: `match_group` = row index // 3 (20 groups of 3), `y` = 1 for the first row of each group
and 0 for the other two, `x1` = `y * 2.0 + normal noise (scale 0.3, seed 0)`, `x2` = pure noise (seed 1).
1. `make_models()` has keys `{"logreg", "hgb"}`.
2. `grouped_folds` with `n_splits=5`: no group id appears in both train and test of any fold, the test sets together cover
   all 60 positions exactly once, and the same seed gives identical folds twice.
3. `grouped_folds` raises `ValueError` when `y` and `groups` have different lengths.
4. `out_of_fold_proba` for `"logreg"` returns 60 probabilities, all between 0 and 1, and the mean probability of the
   `y == 1` rows is greater than the mean probability of the `y == 0` rows (x1 carries the signal).
5. `out_of_fold_proba` works with NaN in `x2` for both models (set a few `x2` values to NaN) and returns no NaN.
6. `out_of_fold_proba` raises `ValueError` when the folds leave a row uncovered (pass only the first 4 of 5 folds).

# Constraints
- Follow AGENTS.md: type hints, docstrings stating inputs and outputs, no em dashes in prose or comments.
- scikit-learn, pandas and numpy only. No new dependencies. Include `from __future__ import annotations`.
- No real patient data anywhere.
