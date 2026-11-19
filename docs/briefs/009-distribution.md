---
title: Distribution summary (mean, SD, percentiles, skewness, kurtosis)
context: AGENTS.md, docs/ANALYSIS_TABLE.md, src/tremor/analysis_table.py, src/tremor/synthetic.py, tests/test_distribution.py
writes: src/tremor/distribution.py
---
# Task
Create `src/tremor/distribution.py`. It describes the shape of each continuous variable in the analysis table
(`docs/ANALYSIS_TABLE.md`), separately for cases (`label == 1`) and controls (`label == 0`): mean, standard
deviation, 5th and 95th percentiles, skewness and excess kurtosis, plus a flag for strongly skewed variables.

Why: the main statistics (`stats.py`) use medians and Mann-Whitney U because ECG intervals and tremor power are
skewed. This table documents that choice in the Methods ("tremor power was strongly right-skewed, so groups were
compared with Mann-Whitney U"), and gives mean and SD for variables that are close to symmetric, such as age.

The file `tests/test_distribution.py` already exists and is the definition of done: every test in it must pass.
Do not create or change any other file.

# Imports and constants (module level, exactly these names)
```python
from scipy import stats as st
from tremor.analysis_table import ECG_FEATURE_COLS, TREMOR_COLS, validate_analysis_table

DISTRIBUTION_VARIABLES = ["age"] + ECG_FEATURE_COLS + TREMOR_COLS
GROUPS = [(0, "control"), (1, "case")]   # (label value, group name), in this output order
MIN_N = 11                               # fewer values than this in a group: statistics are not reported
SKEW_THRESHOLD = 1.0                     # |skewness| above this counts as strongly skewed
OUTPUT_COLUMNS = ["variable", "group", "n", "mean", "sd", "p05", "p95", "skewness", "excess_kurtosis", "skewed"]
```

# Privacy rule (important)
Never report a minimum or maximum: on real data those are single patients' values. Use the 5th and 95th
percentiles instead. And when a group has fewer than `MIN_N` non-missing values, report its `n` but set every
statistic (`mean`, `sd`, `p05`, `p95`, `skewness`, `excess_kurtosis`) to NaN, because statistics from a handful
of patients are close to individual values.

# Functions (exact signatures)

## `group_values(table, column, label) -> pd.Series`
Take `table[column]` with `pd.to_numeric(..., errors="coerce")` as float, keep the rows where `table["label"] ==
label`, drop missing values, and return the result (a float Series; may be empty).

## `describe_values(values) -> dict`
Statistics for one group's values (a float Series with no missing values). Return a dict with exactly these keys:
`n, mean, sd, p05, p95, skewness, excess_kurtosis, skewed`.
- `n = int(len(values))`.
- If `n < MIN_N`: every other value is NaN, except `skewed`, which is False.
- Otherwise:
  - `mean = float(values.mean())`, `sd = float(values.std(ddof=1))`.
  - `p05 = float(values.quantile(0.05))`, `p95 = float(values.quantile(0.95))` (pandas default interpolation).
  - If every value is the same (`values.nunique() < 2`): `skewness` and `excess_kurtosis` are NaN. Otherwise
    `skewness = float(st.skew(values, bias=False))` and
    `excess_kurtosis = float(st.kurtosis(values, fisher=True, bias=False))` (a normal distribution gives about 0).
  - `skewed = bool(abs(skewness) > SKEW_THRESHOLD)`, and False when `skewness` is NaN.

## `distribution_summary(table, columns: list[str]) -> pd.DataFrame`
One row per variable and group: for each variable in `columns` (in order), one row per entry of `GROUPS` (control
first, then case). Each row is `{"variable": column, "group": group_name, **describe_values(group_values(table,
column, label))}`. Return a DataFrame with exactly `OUTPUT_COLUMNS` in that order; `n` is int and `skewed` is bool.

## `run_all(table) -> dict[str, pd.DataFrame]`
Call `validate_analysis_table(table)` first, then return `{"distribution": distribution_summary(table,
DISTRIBUTION_VARIABLES)}`.

## `main(argv: list[str] | None = None) -> int`
Command line, run as `python -m tremor.distribution --synthetic`. Use `argparse` with `parse_args(argv)`:
- `--synthetic` (flag) and `--out` (default `"reports/tables"`).
- Without `--synthetic`: print "Only --synthetic is available here; real data runs through tremor.run_analysis."
  and return 2.
- With it: build `make_analysis_table()` from `tremor.synthetic`, run `run_all`, create the output folder, write
  each result to `<out>/<key>.csv` with `index=False`, print each path written, return 0.
End the file with `if __name__ == "__main__": sys.exit(main())`.

# Constraints
- pandas, numpy and scipy only. Type hints and docstrings. No em dashes. No real patient data.
- Never compute or write a minimum or maximum.
- Synthetic numbers are fake: never describe them as findings in comments or output text.
