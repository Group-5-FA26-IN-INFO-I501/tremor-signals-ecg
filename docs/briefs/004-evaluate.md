---
title: Evaluation metrics with grouped bootstrap
context: AGENTS.md, docs/MODELING_PLAN.md
writes: src/tremor/evaluate.py, tests/test_evaluate.py
---
# Task
Build `src/tremor/evaluate.py`: the metrics from the modeling plan, with confidence intervals that respect matched
groups. You MUST return BOTH files, `src/tremor/evaluate.py` first and `tests/test_evaluate.py` second, each in its own
FILE block. Inputs are 1-D numpy arrays or pandas Series: `y` (0/1 labels), `p` (predicted probability of class 1), and
`groups` (match_group ids, one per row). Because a case and its controls are matched, the bootstrap resamples whole groups,
not rows.

# Interface
```python
def auroc(y, p) -> float: ...
def bootstrap_auroc_ci(y, p, groups, n_boot: int = 1000, alpha: float = 0.05, seed: int = 0) -> tuple[float, float]: ...
def paired_auroc_diff(y, p_a, p_b, groups, n_boot: int = 1000, alpha: float = 0.05, seed: int = 0) -> tuple[float, float, float]: ...
def sens_spec(y, p, threshold: float = 0.5) -> tuple[float, float]: ...
def auroc_by_stratum(y, p, values, edges: list[float]) -> pd.DataFrame: ...
```

# Behavior and edge cases
- `auroc(y, p)`: `sklearn.metrics.roc_auc_score`, but return `float("nan")` instead of raising when `y` has only one class.
- `bootstrap_auroc_ci(...)`: percentile interval. Use `numpy.random.default_rng(seed)`. Each of `n_boot` iterations draws
  group ids with replacement from the unique groups (same number as there are unique groups), stacks the rows of the drawn
  groups (a group drawn twice contributes its rows twice), and computes `auroc`. Skip iterations where the resample has
  one class (NaN). Return `(lower, upper)` = the `alpha/2` and `1 - alpha/2` percentiles of the kept values. If fewer than
  10 iterations are kept, return `(nan, nan)`.
- `paired_auroc_diff(y, p_a, p_b, groups, ...)`: uses the SAME resampled rows for both models in every iteration, so the
  comparison is paired. Returns `(diff, lower, upper)` where `diff = auroc(y, p_a) - auroc(y, p_b)` on the full data and
  the bounds are percentiles of the bootstrap differences, with the same skipping rule.
- `sens_spec(y, p, threshold)`: predict 1 when `p >= threshold`. Sensitivity = TP / (TP + FN), specificity = TN / (TN + FP).
  Return `nan` for a value whose denominator is 0.
- `auroc_by_stratum(y, p, values, edges)`: `values` is a numeric array such as age. Bins are `[edges[i], edges[i+1])`
  using `pandas.cut(..., right=False)`; the last bin includes its right edge. Return a DataFrame with columns
  `stratum` (string like `"[50, 65)"`), `n`, `n_pos`, `auroc` (NaN when a stratum has one class or is empty), one row per bin.
  This is for checking whether age acts as a shortcut.
- Validate that `y`, `p`, `groups` (or `values`) have equal length; raise `ValueError` otherwise.
- Pure functions. No database, no network, no plotting, no file output.

# Tests (tests/test_evaluate.py; tiny arrays, fixed seeds)
1. `auroc([0,0,1,1], [0.1,0.2,0.8,0.9])` is 1.0; with reversed scores `[0.9,0.8,0.2,0.1]` it is 0.0; with all scores equal it is 0.5.
2. `auroc` of all-zero labels is NaN and does not raise.
3. `sens_spec([1,1,0,0], [0.9,0.4,0.6,0.1], threshold=0.5)` is `(0.5, 0.5)`. With no positives, sensitivity is NaN.
4. Build 40 groups of 3 rows (1 case, 2 controls), cases with scores drawn from normal(0.7, 0.15) and controls from
   normal(0.4, 0.15), seed 0. Then `bootstrap_auroc_ci` returns `lower <= auroc(y, p) <= upper`, both within [0, 1], and
   the same seed gives the same interval twice.
5. `paired_auroc_diff` with `p_a == p_b` returns `(0.0, 0.0, 0.0)`.
6. `paired_auroc_diff` where `p_a` is the informative score and `p_b` is pure noise (seed 1) has `diff > 0` and `lower > 0`.
7. `auroc_by_stratum` with ages `[40, 45, 55, 60, 70, 75]`, edges `[30, 50, 65, 80]`, labels `[0,1,0,1,0,1]` and scores
   `[0.1,0.9,0.2,0.8,0.3,0.7]` returns 3 rows with `n` equal to `[2, 2, 2]` and `auroc` equal to `[1.0, 1.0, 1.0]`.
   A stratum whose rows are all one class gives NaN.
8. Mismatched lengths raise `ValueError`.

# Constraints
- Follow AGENTS.md: type hints, docstrings stating inputs and outputs, no em dashes in prose or comments.
- scikit-learn, pandas, numpy only. No new dependencies. Include `from __future__ import annotations`.
- No real patient data anywhere.
