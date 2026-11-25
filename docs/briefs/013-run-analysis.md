---
title: run_analysis: one command to run each analysis part on the real table
context: AGENTS.md, tools/check_outputs.py, src/tremor/build_table.py, src/tremor/modeling.py, tests/test_run_analysis.py
writes: src/tremor/run_analysis.py
---
# Task
Create `src/tremor/run_analysis.py`. It is the one command every real-data analysis goes through:
`python -m tremor.run_analysis --env prod --part stats`. Each part reads the stored analysis table, runs the same
functions as the matching module's `--synthetic` main, suppresses small counts, and writes files that match
`tools/check_outputs.py` exactly. `tests/test_run_analysis.py` already exists and is the definition of done: every
test in it must pass. Change only `src/tremor/run_analysis.py`.

Note on testing: M06 to M09 (quality, effect_sizes, model_checks, distribution) may not be merged yet. The test
skips the parts whose module is missing, so it will show some skips until those land; the parts that can run must
pass. Implement every part regardless, from the specs below.

# Module entry points (already in the repo; call these on the real table)
- `quality.missingness_by_group(table)`, `quality.lead_count_distribution(table)`, `quality.plot_missingness(df)`,
  `quality.suppress_small_counts(df, count_columns)` (the suppression every shared table passes through).
- `stats.run_all(table) -> {"describe_continuous","compare_continuous","describe_categorical","compare_categorical"}`.
- `effect_sizes.effect_size_table(table)`.
- `distribution.run_all(table) -> {"distribution": df}`.
- `modeling.run_comparison(table) -> (summary, roc, calibration)`; also `holdout_split`, `make_models`, `get_xy`.
- `model_checks.bootstrap_auc_ci`, `paired_auc_difference`, `permutation_importance_table`,
  `logistic_coefficients`, `sensitivity_subsets` (see brief 008 for how its main composes them).
- `plots.plot_cohort_flow`, `plot_feature_boxplots`, `plot_lead_heatmap`, `plot_roc_curves`, `plot_calibration`.

# Constants
```python
PARTS = ["quality", "stats", "effects", "distribution", "models", "checks", "figures"]
BOXPLOT_FEATURES = ["tremor_rel_power_median", "tremor_band_power_median", "qtc_bazett_ms", "heart_rate_bpm"]
```

# Loaders (module-level functions, so tests can monkeypatch them)
- `load_table(env) -> pd.DataFrame`: `from tremor.build_table import load_analysis_table; return load_analysis_table(env)`.
- `load_leads(env) -> pd.DataFrame`: open `db.get_conn(env)` and `fetch_df` the per-lead tremor rows for the cohort:
  `SELECT t.study_id, c.label, t.lead, t.band_power, t.rel_band_power, t.peak_freq_hz FROM {tremor_features} t JOIN {cohort} c ON c.study_id = t.study_id`.

# Writing helpers
`_write_csv(df, root, rel)` makes the parent folder and writes `root/rel` with `index=False`, returning the path.
`_save_fig(fig, root, rel)` makes the folder and `fig.savefig(path, dpi=200, bbox_inches="tight")`, returning the path.
All outputs go under `root` (default `reports/real`): `tables/`, `results/`, `figures/` as in `check_outputs.CONTRACT`.

# Part runners (each takes `(table, root, env=None)` and returns the list of paths written)
- `run_quality`: write `tables/missingness.csv` = `suppress_small_counts(missingness_by_group(table), ["control_missing","case_missing"])`; `tables/lead_counts.csv` = `suppress_small_counts(lead_count_distribution(table), ["control_count","case_count"])`; `figures/missingness.png` from `plot_missingness(missingness_by_group(table))`.
- `run_stats`: `r = stats.run_all(table)`. Write `tables/describe_continuous.csv` (r unchanged), `tables/describe_categorical.csv` = `suppress_small_counts(r["describe_categorical"], ["control_count","case_count"])`, `tables/compare_continuous.csv`, `tables/compare_categorical.csv`.
- `run_effects`: `tables/effect_sizes.csv` = `effect_sizes.effect_size_table(table)` (no suppression).
- `run_distribution`: `tables/distribution.csv` = `suppress_small_counts(distribution.run_all(table)["distribution"], ["n"])`.
- `run_models`: `summary, roc, calibration = modeling.run_comparison(table)`; write `results/summary.csv`, `results/roc.csv`, `results/calibration.csv`.
- `run_checks`: replicate brief 008's `main` orchestration on `table` (not the synthetic one): `holdout_split`, fit each `make_models()` model on each `FEATURE_SETS`, predict test probabilities; write `results/auc_ci.csv` (one row per feature set and model: `feature_set, model` + `bootstrap_auc_ci` on the test y and that model's probs), `results/auc_difference.csv` (one row per model: `model` + `paired_auc_difference(y, standard_probs, standard_plus_tremor_probs)`), `results/permutation_importance.csv` (the two `standard_plus_tremor` models' `permutation_importance_table` on the test set, plus a `model` column), `results/lr_coefficients.csv` (`logistic_coefficients` of the fitted `standard_plus_tremor` logistic regression), `results/sensitivity.csv` (for each subset from `sensitivity_subsets(table)`, `modeling.run_comparison(subset)[0]` with a `subset` column).
- `run_figures(table, root, env=None, leads=None)`: if `root/tables/cohort_steps.csv` exists, read it, keep rows whose count is an integer, and `plot_cohort_flow([(step, int(count)), ...])` to `figures/cohort_flow.png`. `plot_feature_boxplots(table, BOXPLOT_FEATURES)` to `figures/feature_boxplots.png`. `leads = load_leads(env)` if `leads is None`; `plot_lead_heatmap(leads)` to `figures/lead_heatmap.png`. `_, roc, calibration = modeling.run_comparison(table)`; `plot_roc_curves(roc)` to `figures/roc_curves.png`, `plot_calibration(calibration)` to `figures/calibration.png`.

Import each module inside its runner (lazy), so a missing not-yet-merged module only affects its own part.

# `run_part(part, env, root="reports/real") -> list[str]`
`table = load_table(env)`, then dispatch to the matching runner via a `RUNNERS` dict.

# `main(argv=None) -> int`
`argparse`: `--env` (demo or prod), `--part` (required, one of `PARTS` or `all`), `--root` (default `reports/real`).
`all` runs every part in `PARTS` order. Print each path written. Return 0. End with `sys.exit(main())`.

# Constraints
pandas plus the repo modules. Type hints and docstrings. No em dashes. Print only paths, never data rows.
