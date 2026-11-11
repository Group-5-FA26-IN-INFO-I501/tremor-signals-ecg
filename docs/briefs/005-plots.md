---
title: Figures for the report and slides
context: AGENTS.md, docs/ANALYSIS_TABLE.md, src/tremor/analysis_table.py, src/tremor/synthetic.py, tests/test_plots.py
writes: src/tremor/plots.py
---
# Task
Create `src/tremor/plots.py`: one function per figure in the final report, plus a helper to save figures and a
command that draws every figure from synthetic data. Each plotting function takes a pandas DataFrame and returns a
matplotlib `Figure`. Figures must stay readable when printed in black and white.

The file `tests/test_plots.py` already exists and is the definition of done: every test in it must pass.
Do not create or change any other file.

# Important technical rule
Create figures with `from matplotlib.figure import Figure` and `fig = Figure(figsize=...)`, then
`ax = fig.add_subplot(...)`. Do NOT use `matplotlib.pyplot` anywhere in this file. Figures made this way work on the
JupyterHub server (no screen) and still display in a notebook when the figure is the last line of a cell.

# Imports and constants (module level, exactly these names)
```python
from matplotlib.figure import Figure
from tremor.analysis_table import LEAD_ORDER

CASE_LABEL = "Parkinson's"
CONTROL_LABEL = "Control"
FEATURE_SET_STYLE = {"standard": "--", "standard_plus_tremor": "-"}      # line style per feature set
MODEL_COLOR = {"logistic_regression": "black", "gradient_boosting": "0.55"}  # black and gray
```
In the analysis table and lead table, `label` 1 is a Parkinson's case and 0 is a control.

# Functions (exact signatures)

## `plot_cohort_flow(steps: list[tuple[str, int]]) -> Figure`
A CONSORT-style flow diagram. `steps` is a list of (label, count) pairs from the first step to the final cohort.
- Raise `ValueError` if there are fewer than 2 steps, or if any count is larger than the count before it.
- One axes with the axis lines hidden (`ax.axis("off")`). Each step is a text box (white fill, black edge, rounded)
  with the exact text `f"{label}\nn = {count:,}"`, stacked top to bottom with an arrow between consecutive boxes.
- Next to each arrow where the count went down, add a text with exactly `f"Excluded: {difference:,}"`.
  When the count did not change, add no exclusion text.

## `plot_feature_boxplots(table, features: list[str]) -> Figure`
- Raise `ValueError` if `features` is empty.
- One row of axes, one axes per feature, in the given order (`fig.add_subplot(1, len(features), i + 1)`), so the
  figure has exactly `len(features)` axes.
- In each axes: two boxes, controls first, then cases, using the non-missing values:
  `bp = ax.boxplot([control_values, case_values], patch_artist=True)`. Set the tick labels with
  `ax.set_xticks([1, 2], [CONTROL_LABEL, CASE_LABEL])`. Do not pass `labels=` to `boxplot`; recent matplotlib
  versions removed that argument and it raises an error.
  Control box: white fill. Case box: light gray fill (`"0.8"`) with hatch `"//"`. Both black edges
  (style them through `bp["boxes"]`). Axes title = the feature name.

## `plot_lead_heatmap(lead_table, value: str = "rel_band_power") -> Figure`
`lead_table` has columns `study_id, label, lead` and the value columns (see `synthetic.make_lead_table`).
- Compute the median of `value` for each (label, lead). Build a 2 x 12 grid: row 0 = controls, row 1 = cases;
  columns in `LEAD_ORDER`. A missing combination is NaN.
- Draw it with `ax.imshow(grid, cmap="viridis", aspect="auto")`. X tick labels exactly `LEAD_ORDER`; y tick labels
  exactly `[CONTROL_LABEL, CASE_LABEL]`. Write each non-NaN value in its cell with format `"{:.3g}"`.
  Add a colorbar labeled with `value`.

## `plot_roc_curves(roc) -> Figure`
`roc` has columns `feature_set, model, fpr, tpr, auc` (the `roc` output of `modeling.run_comparison`).
- One axes. One line per (feature_set, model) pair: line style from `FEATURE_SET_STYLE`, color from `MODEL_COLOR`,
  legend label `f"{model}, {feature_set} (AUC {auc:.2f})"`.
- Plus one dotted gray diagonal from (0, 0) to (1, 1) labeled "Chance". So the axes has (number of pairs + 1) lines.
- Axis limits exactly 0 to 1 on both axes. X label "False positive rate (1 - specificity)", y label
  "True positive rate (sensitivity)". Show the legend.

## `plot_calibration(calibration) -> Figure`
`calibration` has columns `feature_set, model, prob_pred, prob_true`.
- Same styling as the ROC figure, one line with circle markers per (feature_set, model) pair, legend label
  `f"{model}, {feature_set}"`, plus a dotted diagonal labeled "Perfect calibration".
- Axis limits 0 to 1. X label "Predicted probability", y label "Observed share of cases". Show the legend.

## `save_figure(fig, name: str, out_dir: str = "reports/figures") -> Path`
- `name` may contain only letters, digits, `_` and `-`; otherwise raise `ValueError` (this stops paths like
  `../escape`).
- Create `out_dir` if needed, save as `<out_dir>/<name>.png` with `dpi=200, bbox_inches="tight"`, return the `Path`.

## `main(argv: list[str] | None = None) -> int`
Command line, run as `python -m tremor.plots --synthetic`. `argparse` with `parse_args(argv)`:
- `--synthetic` (flag), `--out` (default `"reports/figures"`).
- Without `--synthetic`: print "Only --synthetic is available until the credentialed data is loaded." and
  return 2.
- With it: `table = make_analysis_table()` and `leads = make_lead_table(table)` from `tremor.synthetic`, then save:
  - `cohort_flow` from steps `[("All ECGs (synthetic)", 2000), ("ED or hospital ECGs", 1400),
    ("One ECG per patient", 900), ("Matched cohort", len(table))]`
  - `feature_boxplots` for `["tremor_rel_power_median", "tremor_band_power_median", "qtc_bazett_ms",
    "heart_rate_bpm"]`
  - `lead_heatmap` from `leads`
  - `roc_curves` and `calibration`: inside `try: from tremor.modeling import run_comparison`. If that import fails
    (the modeling module is not merged yet), print a message saying those two figures were skipped. Otherwise use
    `_, roc, cal = run_comparison(table)`.
  Print each saved path and return 0.
End the file with `if __name__ == "__main__": sys.exit(main())`.

# Constraints
- matplotlib, pandas, numpy only (no seaborn, to keep dependencies small). Type hints and docstrings.
- No em dashes. No real patient data. Figures from synthetic data are placeholders, not results.
