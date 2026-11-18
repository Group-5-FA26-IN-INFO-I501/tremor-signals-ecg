---
title: Model uncertainty, feature importance, and sensitivity subsets
context: AGENTS.md, docs/ANALYSIS_TABLE.md, docs/MODELING_PLAN.md, docs/briefs/004-modeling.md, src/tremor/analysis_table.py, tests/test_model_checks.py
writes: src/tremor/model_checks.py
---
# Task
Create `src/tremor/model_checks.py`. `modeling.py` gives one AUC per model. The report also needs:
(1) a 95 percent confidence interval for each AUC, (2) whether adding the tremor features improved AUC by more than
chance, (3) which features the models relied on, and (4) whether the result holds in sensible subsets of the
cohort. This module provides those four checks.

The file `tests/test_model_checks.py` already exists and is the definition of done: every test in it must pass.
Do not create or change any other file. Do not edit `modeling.py`.

# Tools
- **numpy** for the bootstrap resampling (`np.random.default_rng(seed)`, `rng.integers`, `np.percentile`).
- **scikit-learn** for `roc_auc_score` (`sklearn.metrics`) and `permutation_importance` (`sklearn.inspection`).
- **pandas** for result tables.

# Imports and constants (module level, exactly these names)
```python
from sklearn.inspection import permutation_importance
from sklearn.metrics import roc_auc_score

SENSITIVITY_SUBSETS = ["all", "no_atrial_fibrillation", "all_eight_leads"]
```

# Shared bootstrap rule (both bootstrap functions)
Convert `y` to an int numpy array and probabilities to float arrays. `rng = np.random.default_rng(seed)`. Repeat
`n_resamples` times: `idx = rng.integers(0, n, size=n)` (rows with replacement). If `y[idx]` contains only one
class, skip that resample (AUC is undefined). The confidence interval is the percentile interval:
`alpha = 1 - confidence`, `np.percentile(values, [100 * alpha / 2, 100 * (1 - alpha / 2)])`.
`n_resamples_used` is how many resamples were not skipped.

# Functions (exact signatures)

## `bootstrap_auc_ci(y, prob, n_resamples=2000, confidence=0.95, seed=0) -> dict`
Keys exactly: `auc` (on all rows), `ci_low`, `ci_high`, `n_resamples_used`. Same inputs and seed give the same dict.

## `paired_auc_difference(y, prob_a, prob_b, n_resamples=2000, confidence=0.95, seed=0) -> dict`
Model A is the baseline (standard features), model B adds the tremor features. Use the SAME resampled rows for
both models in each resample and store `d = AUC_b - AUC_a`. Keys exactly: `auc_a`, `auc_b`,
`difference` (`auc_b - auc_a` on all rows), `ci_low`, `ci_high`, `p_value`, `n_resamples_used`, where
`p_value = min(1.0, 2 * min(mean(d <= 0), mean(d >= 0)))` (an approximate two-sided bootstrap p-value).

## `permutation_importance_table(model, X, y, n_repeats=20, seed=0) -> pd.DataFrame`
`r = permutation_importance(model, X, y, scoring="roc_auc", n_repeats=n_repeats, random_state=seed)`.
Columns exactly `feature, importance_mean, importance_std` (feature names from `X.columns`), sorted by
`importance_mean` from largest to smallest, index reset. `model` is already fitted.

## `logistic_coefficients(model, feature_names) -> pd.DataFrame`
`model` is a fitted pipeline whose last step is a `LogisticRegression` (as made by `modeling.make_models`), so
`model[-1].coef_[0]` holds one coefficient per feature, on the standardized scale.
- If the last step has no `coef_`, or the number of names does not equal the number of coefficients, raise
  `ValueError`.
- Columns exactly `feature, coefficient, odds_ratio_per_sd` with `odds_ratio_per_sd = np.exp(coefficient)`, sorted
  by the absolute value of `coefficient` from largest to smallest, index reset.

## `sensitivity_subsets(table) -> dict[str, pd.DataFrame]`
Return a dict with keys in exactly the order of `SENSITIVITY_SUBSETS`, each value with its index reset:
`"all"` = the whole table; `"no_atrial_fibrillation"` = rows where `flag_atrial_fibrillation` is False
(atrial fibrillation makes the heartbeat irregular, which disturbs the tremor measurement);
`"all_eight_leads"` = rows where `tremor_n_leads == 8`.

## `main(argv: list[str] | None = None) -> int`
`argparse` with `parse_args(argv)`: `--synthetic` (flag), `--out` (default `"reports/results"`),
`--n-resamples` (int, default 2000).
- Without `--synthetic`: print "Only --synthetic is available here. Real data runs through tremor.run_analysis."
  and return 2.
- With it, import inside `main`: `from tremor import modeling`, `from tremor.analysis_table import FEATURE_SETS`,
  `from tremor.synthetic import make_analysis_table`, and `from sklearn.base import clone`. Then:
  1. `table = make_analysis_table()`; `train, test = modeling.holdout_split(table)`.
  2. For each feature set in `FEATURE_SETS` and each model in `modeling.make_models()`: get `X, y` with
     `modeling.get_xy`, fit `clone(model)` on train, predict probabilities on test, and keep them.
  3. Write to the `--out` folder (create it), all with `index=False`:
     - `auc_ci.csv`: one row per feature set and model: `feature_set, model` plus the `bootstrap_auc_ci` keys.
     - `auc_difference.csv`: one row per model: `model` plus the `paired_auc_difference` keys, with A = standard,
       B = standard_plus_tremor.
     - `permutation_importance.csv`: for both `standard_plus_tremor` models, the importance table on the test set
       plus a `model` column.
     - `lr_coefficients.csv`: `logistic_coefficients` of the `standard_plus_tremor` logistic regression.
     - `sensitivity.csv`: for each subset from `sensitivity_subsets(table)`, the summary from
       `modeling.run_comparison(subset)` (the first of its three results) with a `subset` column added.
  4. Print the file names written and return 0.
End with `if __name__ == "__main__": sys.exit(main())`.

# Constraints
Type hints and docstrings. No em dashes. No real patient data. Synthetic numbers are fake, never findings.
