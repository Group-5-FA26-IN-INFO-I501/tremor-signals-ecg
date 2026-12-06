---
title: Case versus control statistics
context: AGENTS.md, docs/ANALYSIS_TABLE.md, src/tremor/analysis_table.py, src/tremor/synthetic.py, tests/test_stats.py
writes: src/tremor/stats.py
---
# Task
Create `src/tremor/stats.py`. It produces the descriptive tables and the case versus control comparisons for the
report, from the analysis table described in `docs/ANALYSIS_TABLE.md`. In the analysis table, `label` is 1 for a
Parkinson's case and 0 for a matched control.

The file `tests/test_stats.py` already exists and is the definition of done: every test in it must pass.
Do not create or change any other file.

# Imports and constants (module level, exactly these names)
```python
from scipy import stats as st
from scipy.stats import contingency
from tremor.analysis_table import ECG_FEATURE_COLS, FLAG_COLS, TREMOR_COLS, validate_analysis_table

CONTINUOUS_VARIABLES = ["age"] + ECG_FEATURE_COLS + TREMOR_COLS
CATEGORICAL_VARIABLES = ["sex_male"] + FLAG_COLS
ALPHA = 0.05
```

# Shared rule for every function
For a variable, take the column with `pd.to_numeric(..., errors="coerce")` as float, split it into case values
(`label == 1`) and control values (`label == 0`), and drop missing values in each group. For categorical variables
a value counts as "yes" when it equals 1 (True counts as 1). Group sizes (`*_n`) are the non-missing counts.

# Functions (exact signatures and output columns, in this order)

## `adjust_pvalues(pvalues) -> np.ndarray`
Benjamini-Hochberg adjustment with `st.false_discovery_control(p, method="bh")` applied only to the non-missing
p-values. Missing (NaN) p-values stay NaN in the same positions. Returns a float array the same length as the input.

## `describe_continuous(table, columns: list[str]) -> pd.DataFrame`
One row per variable. Columns: `variable, control_n, control_median, control_q1, control_q3, case_n, case_median,
case_q1, case_q3`. Quartiles use pandas `Series.quantile(0.25)` and `quantile(0.75)` (default interpolation).

## `describe_categorical(table, columns: list[str]) -> pd.DataFrame`
One row per variable. Columns: `variable, control_n, control_count, control_pct, case_n, case_count, case_pct`.
`*_count` is the number of yes values (int); `*_pct = 100 * count / n` (NaN when n is 0). Do not round.

## `compare_continuous(table, columns: list[str]) -> pd.DataFrame`
Mann-Whitney U test for each variable:
`res = st.mannwhitneyu(case_values, control_values, alternative="two-sided")`.
- `u_statistic = res.statistic`, `p_value = res.pvalue`.
- `rank_biserial = 2 * U / (case_n * control_n) - 1` (positive means cases tend to have higher values).
- If either group has fewer than 2 values: `u_statistic`, `p_value`, `rank_biserial` are NaN.
- `p_adjusted = adjust_pvalues(p_value column)`; `significant = p_adjusted < ALPHA` (False when NaN), dtype bool.
Then a supplementary Welch t-test on the means (added after the real-data run, at the instructor's suggestion):
`st.ttest_ind(case_values, control_values, equal_var=False, alternative="two-sided")`.
- `mean_difference = mean(cases) - mean(controls)`, `t_statistic = res.statistic`, `t_p_value = res.pvalue`.
- Same rule for fewer than 2 values (all NaN). A constant group gives NaN, not an error.
- `t_p_adjusted = adjust_pvalues(t_p_value column)`, adjusted as its own family, separate from the Mann-Whitney p
  values; `t_significant = t_p_adjusted < ALPHA` (False when NaN), dtype bool.
- Mann-Whitney stays the main test because several variables are skewed; the t-test shows whether a conclusion
  depends on the choice of test.
Columns: `variable, case_n, control_n, u_statistic, p_value, rank_biserial, p_adjusted, significant,
mean_difference, t_statistic, t_p_value, t_p_adjusted, t_significant`.

## `compare_categorical(table, columns: list[str]) -> pd.DataFrame`
Build the 2 x 2 table `[[case_yes, case_no], [control_yes, control_no]]`.
- If either group is empty: `test` is None and `p_value`, `odds_ratio` are NaN.
- If a column of the 2 x 2 table sums to 0 (nobody, or everybody, has the value): `test = "none"`, p and OR NaN.
- Otherwise compute expected counts with `contingency.expected_freq(t)`. If any expected count is below 5 use
  `st.fisher_exact(t, alternative="two-sided")` and `test = "fisher"`; otherwise use
  `st.chi2_contingency(t, correction=True)` and `test = "chi-square"`. Take `.pvalue` from the result.
- `odds_ratio = contingency.odds_ratio(t, kind="sample").statistic` (wrap in `np.errstate(divide="ignore",
  invalid="ignore")`; it may be 0 or inf when a cell is 0, and that is fine).
- `case_pct`, `control_pct` as in `describe_categorical`. `p_adjusted` and `significant` as above.
Columns: `variable, case_n, control_n, case_pct, control_pct, test, p_value, odds_ratio, p_adjusted, significant`.

## `run_all(table) -> dict[str, pd.DataFrame]`
Call `validate_analysis_table(table)` first. Return exactly these four keys:
`"describe_continuous"` and `"compare_continuous"` (with `CONTINUOUS_VARIABLES`),
`"describe_categorical"` and `"compare_categorical"` (with `CATEGORICAL_VARIABLES`).

## `main(argv: list[str] | None = None) -> int`
Command line, run as `python -m tremor.stats --synthetic`. Use `argparse` with `parse_args(argv)`:
- `--synthetic` (flag) and `--out` (default `"reports/tables"`).
- Without `--synthetic`: print "Only --synthetic is available until the credentialed data is loaded." and
  return 2.
- With it: build `make_analysis_table()` from `tremor.synthetic`, run `run_all`, create the output folder, write
  each result to `<out>/<key>.csv` with `index=False`, print each path written, return 0.
End the file with `if __name__ == "__main__": sys.exit(main())`.

# Constraints
- pandas, numpy and scipy only. Type hints and docstrings. No em dashes. No real patient data.
- Synthetic numbers are fake: never describe them as findings in comments or output text.
