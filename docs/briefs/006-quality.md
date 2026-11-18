---
title: Data quality checks and small-count suppression
context: AGENTS.md, docs/ANALYSIS_TABLE.md, src/tremor/analysis_table.py, src/tremor/synthetic.py, tests/test_quality.py
writes: src/tremor/quality.py
---
# Task
Create `src/tremor/quality.py`. Before we trust any result, we need to know how complete the data is: how many
values are missing for each variable in each group, and how many ECG leads were usable for the tremor features.
This module also provides the small-count suppression that every shared table must pass through: counts from 1 to
10 are replaced by the text "<11" so that no table can single out a few patients.

The file `tests/test_quality.py` already exists and is the definition of done: every test in it must pass.
Do not create or change any other file. In the analysis table, `label` 1 is a Parkinson's case, 0 a control.

# Tools
- **pandas** for the tables (counting, group splits).
- **numpy** for NaN handling and bar positions.
- **matplotlib** for the figure: `from matplotlib.figure import Figure` only. Do NOT import `matplotlib.pyplot`.

# Imports and constants (module level, exactly these names)
```python
from matplotlib.figure import Figure
from tremor.analysis_table import DEMOGRAPHIC_COLS, ECG_FEATURE_COLS, TREMOR_COLS, validate_analysis_table

CHECK_COLUMNS = DEMOGRAPHIC_COLS + ECG_FEATURE_COLS + TREMOR_COLS
SUPPRESS_BELOW = 11
CASE_LABEL = "Parkinson's"
CONTROL_LABEL = "Control"
```

# Functions (exact signatures)

## `missingness_by_group(table, columns: list[str] = CHECK_COLUMNS) -> pd.DataFrame`
For each variable, convert the column with `pd.to_numeric(..., errors="coerce")`, split by `label`, and count:
`*_n` = number of rows in the group (missing included), `*_missing` = number of missing values (int),
`*_missing_pct = 100 * missing / n` (NaN if n is 0). One row per variable, in the given order. Columns exactly:
`variable, control_n, control_missing, control_missing_pct, case_n, case_missing, case_missing_pct`.

## `lead_count_distribution(table) -> pd.DataFrame`
Always exactly 9 rows, for `tremor_n_leads` = 0, 1, ..., 8 in that order (a value nobody has gets a count of 0).
Columns exactly: `tremor_n_leads, control_count, case_count` (ints).

## `suppress_small_counts(df, count_columns: list[str], threshold: int = SUPPRESS_BELOW) -> pd.DataFrame`
Return a NEW DataFrame (do not modify `df`). For each column in `count_columns`:
- Values greater than 0 and less than `threshold` become the text `f"<{threshold}"` (for example "<11").
  Zero stays 0. Larger values stay as they are. The column becomes dtype object.
- The matching percentage column is found by name: if the count column ends with `_count`, replace that ending
  with `_pct` (`control_count` gives `control_pct`); otherwise add `_pct` (`case_missing` gives
  `case_missing_pct`). If that column exists, set it to NaN in the rows that were suppressed.

## `plot_missingness(missing_df) -> Figure`
Input: the output of `missingness_by_group`. One axes with a horizontal bar chart (`ax.barh`):
- y positions `0 .. n-1`, one per variable; control bars at `y - 0.2`, case bars at `y + 0.2`, both `height=0.4`.
- Control bars: white fill, black edge, label `CONTROL_LABEL`. Case bars: fill `"0.8"`, black edge, hatch `"//"`,
  label `CASE_LABEL`. (So the axes has exactly 2 bars per variable.)
- `ax.set_yticks(y, list of variable names)`, then `ax.invert_yaxis()` so the first variable is at the top.
- x limits exactly 0 to 100, x label exactly `"Missing (%)"`, and a legend.

## `main(argv: list[str] | None = None) -> int`
`argparse` with `parse_args(argv)`: `--synthetic` (flag), `--out-tables` (default `"reports/tables"`),
`--out-figures` (default `"reports/figures"`).
- Without `--synthetic`: print "Only --synthetic is available here. Real data runs through tremor.run_analysis."
  and return 2.
- With it: `table = make_analysis_table()` (from `tremor.synthetic`), `validate_analysis_table(table)`, create both
  folders, then write `missingness.csv` (suppressed on `control_missing`, `case_missing`), `lead_counts.csv`
  (suppressed on `control_count`, `case_count`), and the figure `missingness.png` (`dpi=200,
  bbox_inches="tight"`). Print the paths and return 0.
End with `if __name__ == "__main__": sys.exit(main())`.

# Constraints
Type hints and docstrings. No em dashes. No real patient data. Synthetic numbers are fake, never findings.
