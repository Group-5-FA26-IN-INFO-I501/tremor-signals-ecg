---
title: Bootstrap confidence intervals for case versus control differences
context: AGENTS.md, docs/ANALYSIS_TABLE.md, src/tremor/analysis_table.py, src/tremor/synthetic.py, tests/test_effect_sizes.py
writes: src/tremor/effect_sizes.py
---
# Task
Create `src/tremor/effect_sizes.py`. A p-value says whether two groups differ; the report also needs **how much**
they differ, with a 95 percent confidence interval. For the tremor features and a few key ECG measurements, this
module computes the difference in medians (Parkinson's minus control) and a bootstrap confidence interval for it.

The file `tests/test_effect_sizes.py` already exists and is the definition of done: every test in it must pass.
Do not create or change any other file. In the analysis table, `label` 1 is a Parkinson's case, 0 a control.

# Tools
- **numpy** for the resampling: `np.random.default_rng(seed)`, `rng.choice`, `np.median`, `np.percentile`.
- **pandas** for reading columns and building the result table.
(We resample with numpy directly instead of `scipy.stats.bootstrap` so results are identical across scipy versions.)

# Imports and constants (module level, exactly these names)
```python
from tremor.analysis_table import TREMOR_COLS, validate_analysis_table

EFFECT_VARIABLES = TREMOR_COLS + ["qtc_bazett_ms", "heart_rate_bpm", "qrs_ms"]
```

# Functions (exact signatures)
In every function, first clean each group: convert to float with `pd.to_numeric(..., errors="coerce")` and drop NaN.

## `median_difference(case_values, control_values) -> float`
`median(case) - median(control)`. If either group is empty after cleaning, return NaN.

## `bootstrap_median_difference(case_values, control_values, n_resamples: int = 2000, confidence: float = 0.95, seed: int = 0) -> tuple[float, float]`
- If either group has fewer than 2 values, return `(nan, nan)`.
- `rng = np.random.default_rng(seed)`. Repeat `n_resamples` times: draw a resample of the cases with replacement
  (same size as the cases), then a resample of the controls with replacement (same size as the controls), and store
  `median(case_resample) - median(control_resample)`.
- `alpha = 1 - confidence`. Return `(np.percentile(diffs, 100 * alpha / 2), np.percentile(diffs, 100 * (1 - alpha / 2)))`
  as two floats (the percentile interval).

## `effect_size_table(table, columns: list[str] = EFFECT_VARIABLES, n_resamples: int = 2000, confidence: float = 0.95, seed: int = 0) -> pd.DataFrame`
One row per variable, in the given order, using the same `seed` for every variable. Columns exactly:
`variable, case_n, control_n, case_median, control_median, median_difference, ci_low, ci_high, ci_excludes_zero`.
`*_n` are non-missing counts; `ci_excludes_zero` is a bool: True when `ci_low > 0` or `ci_high < 0`.

## `main(argv: list[str] | None = None) -> int`
`argparse` with `parse_args(argv)`: `--synthetic` (flag), `--out` (default `"reports/tables"`),
`--n-resamples` (int, default 2000).
- Without `--synthetic`: print "Only --synthetic is available here. Real data runs through tremor.run_analysis."
  and return 2.
- With it: `table = make_analysis_table()`, `validate_analysis_table(table)`, compute `effect_size_table` with
  `n_resamples`, create the folder, write `effect_sizes.csv` (`index=False`), print the table, return 0.
End with `if __name__ == "__main__": sys.exit(main())`.

# Constraints
Type hints and docstrings (say that the interval is a percentile bootstrap). No em dashes. No real patient data.
